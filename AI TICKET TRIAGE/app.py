import hashlib
import html
import json
import os
import re
import time
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from groq import (
    APITimeoutError,
    APIConnectionError,
    APIError,
    APIStatusError,
    AuthenticationError,
    Groq,
    GroqError,
    RateLimitError,
)
from streamlit.errors import StreamlitSecretNotFoundError

from groq_rate_limiting import (
    RollingRequestLimiter,
    bounded_retry_delay,
    classify_rate_limit,
    create_triage_state,
    rows_by_status,
    successful_results,
    unfinished_indexes,
)

GROQ_API_BASE_URL = "https://api.groq.com"
GROQ_CHAT_COMPLETIONS_PATH = "/openai/v1/chat/completions"
MODEL_NAME = "openai/gpt-oss-20b"
DEFAULT_GROQ_RPM_LIMIT = 10
DEFAULT_GROQ_REQUEST_INTERVAL_SECONDS = 7.0
DEFAULT_GROQ_MAX_RETRIES = 3
REQUIRED_COLUMNS = [
    "ticket_id",
    "customer_tier",
    "channel",
    "subject",
    "description",
    "created_at",
]
TRIAGE_COLUMNS = ["ticket_id", "customer_tier", "subject", "description"]
VALID_CATEGORIES = {"Billing", "Technical", "Account", "Feature Request", "Other"}
VALID_PRIORITIES = {"P1", "P2", "P3", "P4"}
PRIORITY_ORDER = ["P1", "P2", "P3", "P4"]
CATEGORY_ORDER = ["Billing", "Technical", "Account", "Feature Request", "Other"]
VALID_CUSTOMER_TIERS = {"Free", "Pro", "Enterprise"}
VALID_CHANNELS = {"Email", "Chat", "Phone"}
TRIAGE_DISPLAY_COLUMNS = [
    "ticket_id",
    "customer_tier",
    "channel",
    "subject",
    "category",
    "priority",
    "priority_reason",
    "reply",
    "status",
]
PRIORITY_RANK = {priority: rank for rank, priority in enumerate(PRIORITY_ORDER)}
SAFE_REPLY = (
    "Thank you for reaching out. The team will review your message. "
    "Could you please share a few more details?"
)
REPLY_RISK_PATTERNS = [
    re.compile(r"\b(?:refunds?|money[\s-]+back|credits?|discounts?)\b", re.IGNORECASE),
    re.compile(r"\bdeliver(?:y|ies|ed|ing)?\b", re.IGNORECASE),
    re.compile(r"\b(?:within|in)\b[^.!?\n]{0,40}\b(?:hours?|days?|weeks?)\b", re.IGNORECASE),
    re.compile(
        r"\b(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}"
        r"(?:[-/]\d{2,4})?|\d{1,2}[-/]\d{2,4})\b"
        r"|\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
        r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|"
        r"dec(?:ember)?)\.?\s+\d{1,2}(?:st|nd|rd|th)?(?:,\s*\d{4})?\b"
        r"|\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
        r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|"
        r"dec(?:ember)?)\.?,?\s+\d{4}\b"
        r"|\b\d{1,2}(?:st|nd|rd|th)?\s+(?:jan(?:uary)?|feb(?:ruary)?|"
        r"mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|"
        r"sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
        r"(?:,?\s+\d{4})?\b"
        r"|\b(?:today|tomorrow|yesterday|next\s+(?:week|month|monday|tuesday|"
        r"wednesday|thursday|friday|saturday|sunday)|monday|tuesday|wednesday|"
        r"thursday|friday|saturday|sunday|soon|shortly)\b",
        re.IGNORECASE,
    ),
]


class GroqRequestError(RuntimeError):
    pass


def get_positive_int_setting(name: str, default: int) -> int:
    value = str(get_setting(name, default)).strip()
    try:
        parsed = int(value)
    except ValueError:
        return default
    return parsed if parsed > 0 else default


def get_nonnegative_int_setting(name: str, default: int) -> int:
    value = str(get_setting(name, default)).strip()
    try:
        parsed = int(value)
    except ValueError:
        return default
    return parsed if parsed >= 0 else default


def get_positive_float_setting(name: str, default: float) -> float:
    value = str(get_setting(name, default)).strip()
    try:
        parsed = float(value)
    except ValueError:
        return default
    return parsed if parsed >= 0 else default


def get_setting(name: str, default: object) -> object:
    try:
        secret_value = st.secrets.get(name)
    except StreamlitSecretNotFoundError:
        secret_value = None
    if secret_value is not None:
        return secret_value
    return os.getenv(name, default)


def get_groq_rate_settings() -> tuple[int, float, int]:
    load_dotenv(
        dotenv_path=Path(__file__).resolve().parent / ".env",
        override=False,
    )
    return (
        get_positive_int_setting(
            "GROQ_RPM_LIMIT",
            DEFAULT_GROQ_RPM_LIMIT,
        ),
        get_positive_float_setting(
            "GROQ_REQUEST_INTERVAL_SECONDS",
            DEFAULT_GROQ_REQUEST_INTERVAL_SECONDS,
        ),
        get_nonnegative_int_setting(
            "GROQ_MAX_RETRIES",
            DEFAULT_GROQ_MAX_RETRIES,
        ),
    )


def get_groq_api_key() -> str | None:
    try:
        api_key = st.secrets["GROQ_API_KEY"]
    except (StreamlitSecretNotFoundError, KeyError):
        api_key = None

    normalized_key = normalize_api_key(api_key)
    if normalized_key:
        return normalized_key

    environment_key = normalize_api_key(os.getenv("GROQ_API_KEY"))
    dotenv_path = Path(__file__).resolve().parent / ".env"
    load_dotenv(dotenv_path=dotenv_path, override=True)
    dotenv_key = normalize_api_key(os.getenv("GROQ_API_KEY"))
    return dotenv_key or environment_key


def normalize_api_key(value: object) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    api_key = value.strip()
    normalized_key = api_key.casefold()
    placeholders = {
        "your_key_here",
        "your_groq_api_key_here",
        "your_actual_new_key",
        "your_api_key_here",
        "replace_with_your_api_key",
        "changeme",
        "placeholder",
    }
    if normalized_key in placeholders or normalized_key.startswith(
        ("your_", "your ", "your-", "<", "replace_", "insert_", "enter_")
    ):
        return None
    return api_key


def get_model_name() -> str:
    try:
        configured_model = st.secrets.get("GROQ_MODEL")
    except StreamlitSecretNotFoundError:
        configured_model = None

    if isinstance(configured_model, str) and configured_model.strip():
        return configured_model.strip()

    load_dotenv(
        dotenv_path=Path(__file__).resolve().parent / ".env",
        override=False,
    )
    configured_model = os.getenv("GROQ_MODEL", MODEL_NAME).strip()
    return configured_model or MODEL_NAME


def redact_sensitive_text(value: str) -> str:
    value = re.sub(
        r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]+",
        r"\1[REDACTED]",
        value,
    )
    return re.sub(r"(?i)\bgsk_[A-Za-z0-9_-]+\b", "[REDACTED]", value)


def format_groq_error(error: BaseException) -> str:
    detail = None
    if isinstance(error, APIStatusError):
        body = error.body
        if isinstance(body, dict):
            error_body = body.get("error")
            if isinstance(error_body, dict):
                detail = error_body.get("message")
        if not detail:
            detail = error.message
        status = f"HTTP {error.status_code}"
    else:
        detail = str(error)
        status = "request"

    if not detail:
        detail = error.__class__.__name__
    return f"Groq API {status} failed: {redact_sensitive_text(str(detail))}"


def test_groq_connection(
    client: Groq,
    model_name: str,
    request_limiter: RollingRequestLimiter,
) -> None:
    try:
        model_ids = {
            model.id
            for model in request_limiter.execute(client.models.list).data
        }
    except (AuthenticationError, APIStatusError, APIConnectionError, APIError) as error:
        raise GroqRequestError(format_groq_error(error)) from error

    if model_name not in model_ids:
        available_models = ", ".join(sorted(model_ids)) or "none"
        raise GroqRequestError(
            f"Configured Groq model '{model_name}' is unavailable. "
            f"Available models: {available_models}."
        )


def build_ticket_message(ticket: dict[str, object]) -> str:
    fields = []
    for column in TRIAGE_COLUMNS:
        value = ticket[column]
        value_text = "" if pd.isna(value) else str(value)
        fields.append(f"{column}: {html.escape(value_text, quote=False)}")
    return "<ticket>\n" + "\n".join(fields) + "\n</ticket>"


def has_unsafe_reply_content(reply: str) -> bool:
    return any(pattern.search(reply) for pattern in REPLY_RISK_PATTERNS)


def validate_model_output(content: str | None) -> dict[str, str] | None:
    if not isinstance(content, str):
        return None

    try:
        result = json.loads(content)
    except json.JSONDecodeError:
        return None

    expected_keys = {"category", "priority", "priority_reason", "reply"}
    if not isinstance(result, dict) or set(result) != expected_keys:
        return None
    if not all(isinstance(result[key], str) for key in expected_keys):
        return None
    if result["category"] not in VALID_CATEGORIES:
        return None
    if result["priority"] not in VALID_PRIORITIES:
        return None
    if not result["priority_reason"].strip() or "\n" in result["priority_reason"]:
        return None
    if not result["reply"].strip() or len(result["reply"].split()) > 100:
        return None
    return result


def get_retry_delay(error: RateLimitError, retry_number: int) -> float:
    details = classify_rate_limit(error)
    return bounded_retry_delay(details, retry_number)


def format_rate_limit_error(error: RateLimitError) -> str:
    details = classify_rate_limit(error)
    kind = "TPM" if details.kind == "TPM" else "RPM"
    if details.kind == "UNKNOWN":
        kind = "rate"
    limit_text = ""
    if details.kind == "TPM" and details.limit_tokens is not None:
        limit_text = f" (limit: {details.limit_tokens} tokens/minute)"
    elif details.kind == "RPM" and details.limit_requests is not None:
        limit_text = f" (limit: {details.limit_requests} requests/minute)"
    retry_text = (
        f" Retry after {details.retry_after_seconds:g} seconds."
        if details.retry_after_seconds
        else ""
    )
    return (
        f"Groq {kind} limit exceeded{limit_text}.{retry_text} "
        f"{format_groq_error(error)}"
    )


def triage_ticket(
    client: Groq,
    system_prompt: str,
    ticket: dict[str, object],
    model_name: str,
    request_limiter: RollingRequestLimiter,
    max_retries: int,
) -> dict[str, object]:
    ticket_message = build_ticket_message(ticket)

    for attempt in range(max_retries + 1):
        try:
            response = request_limiter.execute(
                lambda: client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": ticket_message},
                    ],
                    temperature=0.2,
                    response_format={"type": "json_object"},
                    max_completion_tokens=300,
                )
            )
        except AuthenticationError as error:
            raise GroqRequestError(format_groq_error(error)) from error
        except RateLimitError as error:
            if attempt < max_retries:
                time.sleep(get_retry_delay(error, attempt + 1))
                continue
            raise GroqRequestError(format_rate_limit_error(error)) from error
        except APITimeoutError as error:
            if attempt < 2:
                time.sleep(attempt + 1)
                continue
            raise GroqRequestError(format_groq_error(error)) from error
        except APIConnectionError as error:
            if attempt < 2:
                time.sleep(attempt + 1)
                continue
            raise GroqRequestError(format_groq_error(error)) from error
        except APIStatusError as error:
            if error.status_code >= 500 and attempt < 2:
                time.sleep(attempt + 1)
                continue
            raise GroqRequestError(format_groq_error(error)) from error
        except APIError as error:
            raise GroqRequestError(format_groq_error(error)) from error

        try:
            choices = response.choices
            content = choices[0].message.content if choices else None
        except (AttributeError, IndexError, TypeError):
            raise GroqRequestError(
                "Groq returned an unexpected response structure."
            )
        if not content:
            raise GroqRequestError("Groq returned an empty response.")
        result = validate_model_output(content)
        if result is None:
            raise GroqRequestError(
                "Groq returned invalid or incomplete JSON."
            )

        reply_flagged = has_unsafe_reply_content(result["reply"])
        if reply_flagged:
            result["reply"] = SAFE_REPLY
        result["reply_flagged"] = reply_flagged
        result["manual_review"] = False
        result["triage_error"] = None
        return result

    raise GroqRequestError("Groq request failed after retries.")


def process_ticket_batch(
    *,
    client: Groq,
    system_prompt: str,
    ticket_records: list[dict[str, object]],
    model_name: str,
    request_limiter: RollingRequestLimiter,
    max_retries: int,
    state: dict[str, object],
    ticket_indexes: list[int],
    progress: object,
) -> None:
    rows = state["rows"]
    for completed, ticket_index in enumerate(ticket_indexes, start=1):
        ticket = ticket_records[ticket_index]
        row = rows[ticket_index]
        row["status"] = "pending"
        row["error"] = None
        try:
            result = triage_ticket(
                client,
                system_prompt,
                ticket,
                model_name,
                request_limiter,
                max_retries,
            )
            result["ticket_id"] = (
                "" if pd.isna(ticket["ticket_id"]) else str(ticket["ticket_id"])
            )
            row["result"] = result
            row["status"] = "success"
        except GroqRequestError as error:
            row["status"] = "failed"
            row["error"] = str(error)

        progress.progress(
            completed / len(ticket_indexes),
            text=f"Processed {completed} of {len(ticket_indexes)} selected tickets",
        )


def sort_triage_rows(frame: pd.DataFrame) -> pd.DataFrame:
    sortable = frame.assign(
        _priority_rank=frame["priority"].map(PRIORITY_RANK),
        _created_at_sort=pd.to_datetime(frame["created_at"], errors="coerce", utc=True),
    )
    return (
        sortable.sort_values(
            ["is_enterprise_p1", "_priority_rank", "_created_at_sort"],
            ascending=[False, True, True],
            kind="stable",
            na_position="last",
        )
        .drop(columns=["_priority_rank", "_created_at_sort"])
    )


def assert_enterprise_p1_ordering(frame: pd.DataFrame) -> None:
    enterprise_p1_flags = frame["is_enterprise_p1"].tolist()
    assert enterprise_p1_flags == sorted(enterprise_p1_flags, reverse=True)
    assert frame["status"].isin(
        ["Open", "Open - Escalate (never auto-close)"]
    ).all()
    assert frame.loc[frame["is_enterprise_p1"], "status"].eq(
        "Open - Escalate (never auto-close)"
    ).all()


st.set_page_config(page_title="Support Ticket Triage Assistant")
st.title("Support Ticket Triage Assistant")

uploaded_file = st.file_uploader("Upload support tickets", type=["csv"])
if uploaded_file is None:
    st.info("Upload a CSV file to preview and summarize support tickets.")
    st.stop()

file_bytes = uploaded_file.getvalue()
try:
    tickets = pd.read_csv(uploaded_file)
except (
    pd.errors.EmptyDataError,
    pd.errors.ParserError,
    UnicodeDecodeError,
    OSError,
    ValueError,
) as error:
    st.error(f"Could not read the uploaded CSV: {error}")
    st.stop()

if tickets.empty:
    st.error("The uploaded CSV contains no ticket rows.")
    st.stop()

missing_columns = [
    column for column in REQUIRED_COLUMNS if column not in tickets.columns
]
if missing_columns:
    st.error("The uploaded CSV is missing required columns: " + ", ".join(missing_columns))
    st.stop()

invalid_tiers = tickets.loc[
    ~tickets["customer_tier"].isin(VALID_CUSTOMER_TIERS), "customer_tier"
].drop_duplicates()
if not invalid_tiers.empty:
    invalid_tier_labels = [
        "Missing" if pd.isna(value) else str(value) for value in invalid_tiers
    ]
    st.warning(
        "Unexpected customer_tier values (expected Free, Pro, or Enterprise): "
        + ", ".join(invalid_tier_labels)
    )

invalid_channels = tickets.loc[
    ~tickets["channel"].isin(VALID_CHANNELS), "channel"
].drop_duplicates()
if not invalid_channels.empty:
    invalid_channel_labels = [
        "Missing" if pd.isna(value) else str(value) for value in invalid_channels
    ]
    st.warning(
        "Unexpected channel values (expected Email, Chat, or Phone): "
        + ", ".join(invalid_channel_labels)
    )

st.subheader("Ticket preview")
st.dataframe(tickets)

if "status" in tickets.columns:
    ticket_statuses = tickets["status"].astype("string").str.strip().str.casefold()
    open_tickets = tickets.loc[
        ticket_statuses.eq("open")
        | ticket_statuses.str.startswith("open - escalate", na=False)
    ]
else:
    open_tickets = tickets
    st.caption("No status column was provided; all uploaded tickets are counted as open.")


def show_counts(title: str, column: str) -> None:
    st.subheader(title)
    counts = open_tickets[column].fillna("Missing").value_counts()
    metric_columns = st.columns(max(len(counts), 1))
    for metric_column, (label, count) in zip(metric_columns, counts.items()):
        metric_column.metric(str(label), int(count))
    st.bar_chart(counts)


show_counts("Open tickets by channel", "channel")
show_counts("Open tickets by customer tier", "customer_tier")

st.subheader("AI triage")
triage_scope = st.radio(
    "Tickets to triage",
    ["First N tickets", "All tickets"],
    horizontal=True,
)
if triage_scope == "First N tickets":
    ticket_limit = st.number_input(
        "Number of tickets",
        min_value=1,
        value=20,
        step=1,
    )
else:
    ticket_limit = len(tickets)

ticket_count = min(int(ticket_limit), len(tickets))
triage_source = tickets.head(ticket_count).reset_index(drop=True).copy()
triage_inputs = triage_source.loc[:, TRIAGE_COLUMNS]
selection_signature = (
    hashlib.sha256(file_bytes).hexdigest(),
    triage_scope,
    ticket_count,
)

prompt_path = Path(__file__).resolve().parent / "prompts" / "triage_prompt_v2.txt"
try:
    prompt_template = prompt_path.read_text(encoding="utf-8")
except OSError as error:
    st.error(f"Could not load the triage system prompt: {error}")
    st.stop()

cached_results = st.session_state.get("triage_results")
if (
    cached_results
    and cached_results.get("signature") != selection_signature
):
    cached_results = None

if st.button("Run Triage"):
    api_key = get_groq_api_key()
    if api_key is None:
        st.error(
            "GROQ_API_KEY is missing or still set to the placeholder. "
            "For local use, copy .env.example to .env and replace "
            "your_groq_api_key_here with your Groq key. For Streamlit Community Cloud, "
            "add GROQ_API_KEY to App settings > Secrets. The .env.example "
            "template is not loaded automatically."
        )
        st.stop()

    system_prompt = prompt_template
    model_name = get_model_name()
    rpm_limit, request_interval, max_retries = get_groq_rate_settings()
    request_limiter = RollingRequestLimiter(
        rpm_limit=rpm_limit,
        request_interval_seconds=request_interval,
    )
    try:
        # The SDK adds /openai/v1/chat/completions to this host root.
        client = Groq(
            api_key=api_key,
            base_url=GROQ_API_BASE_URL,
            max_retries=0,
            timeout=30.0,
        )
    except GroqError as error:
        st.error(format_groq_error(error))
        st.stop()

    try:
        test_groq_connection(client, model_name, request_limiter)
    except GroqRequestError as error:
        st.error(str(error))
        st.stop()
    progress = st.progress(0.0, text="Starting ticket triage...")
    ticket_records = triage_inputs.to_dict(orient="records")
    state = create_triage_state(selection_signature, len(ticket_records))
    st.session_state["triage_results"] = state
    process_ticket_batch(
        client=client,
        system_prompt=system_prompt,
        ticket_records=ticket_records,
        model_name=model_name,
        request_limiter=request_limiter,
        max_retries=max_retries,
        state=state,
        ticket_indexes=list(range(len(ticket_records))),
        progress=progress,
    )
    cached_results = state

if cached_results and cached_results["signature"] == selection_signature:
    result_rows = cached_results["rows"]
    successful_rows = successful_results(cached_results)
    failed_rows = rows_by_status(cached_results, "failed")
    pending_rows = rows_by_status(cached_results, "pending")

    if failed_rows or pending_rows:
        retry_indexes = unfinished_indexes(cached_results)
        if st.button("Retry Failed Tickets"):
            api_key = get_groq_api_key()
            if api_key is None:
                st.error("GROQ_API_KEY is missing or invalid.")
                st.stop()
            rpm_limit, request_interval, max_retries = get_groq_rate_settings()
            request_limiter = RollingRequestLimiter(
                rpm_limit=rpm_limit,
                request_interval_seconds=request_interval,
            )
            try:
                client = Groq(
                    api_key=api_key,
                    base_url=GROQ_API_BASE_URL,
                    max_retries=0,
                    timeout=30.0,
                )
                test_groq_connection(client, get_model_name(), request_limiter)
            except (GroqError, GroqRequestError) as error:
                st.error(format_groq_error(error) if isinstance(error, GroqError) else str(error))
                st.stop()
            retry_progress = st.progress(
                0.0,
                text="Retrying unsuccessful tickets...",
            )
            process_ticket_batch(
                client=client,
                system_prompt=prompt_template,
                ticket_records=triage_inputs.to_dict(orient="records"),
                model_name=get_model_name(),
                request_limiter=request_limiter,
                max_retries=max_retries,
                state=cached_results,
                ticket_indexes=retry_indexes,
                progress=retry_progress,
            )
            successful_rows = successful_results(cached_results)
            failed_rows = rows_by_status(cached_results, "failed")
            pending_rows = rows_by_status(cached_results, "pending")

    status_columns = st.columns(3)
    status_columns[0].metric("Successfully triaged", len(successful_rows))
    status_columns[1].metric("Failed", len(failed_rows))
    status_columns[2].metric("Pending", len(pending_rows))

    if not successful_rows:
        for row in failed_rows:
            st.error(row["error"])
        st.stop()

    model_results = pd.DataFrame(successful_rows).drop(columns=["ticket_id"])
    successful_indexes = [
        row["ticket_index"]
        for row in result_rows
        if row["status"] == "success"
    ]
    successful_source = triage_source.iloc[successful_indexes].reset_index(drop=True)
    triaged_tickets = pd.concat(
        [successful_source, model_results.reset_index(drop=True)],
        axis=1,
    )
    triaged_tickets["is_enterprise_p1"] = (
        triaged_tickets["customer_tier"].eq("Enterprise")
        & triaged_tickets["priority"].eq("P1")
    )
    triaged_tickets["status"] = "Open"
    triaged_tickets.loc[
        triaged_tickets["is_enterprise_p1"], "status"
    ] = "Open - Escalate (never auto-close)"
    triaged_tickets = sort_triage_rows(triaged_tickets)
    assert_enterprise_p1_ordering(triaged_tickets)

    enterprise_p1_count = int(triaged_tickets["is_enterprise_p1"].sum())
    if enterprise_p1_count:
        st.warning(
            f"{enterprise_p1_count} Enterprise P1 ticket(s) require escalation. "
            "They remain open and must never be auto-closed."
        )

    result_frame = pd.DataFrame(successful_rows)
    manual_review_count = int(result_frame["manual_review"].sum())
    flagged_reply_count = int(result_frame["reply_flagged"].sum())
    if manual_review_count:
        st.warning(
            f"{manual_review_count} ticket(s) could not be triaged reliably; "
            "they are marked for manual review."
        )
    if flagged_reply_count:
        st.warning(
            f"{flagged_reply_count} reply/replies contained "
            "restricted wording and were replaced with a safe reply."
        )
    for row in failed_rows:
        st.error(row["error"])

    tier_values = triaged_tickets["customer_tier"].fillna("Missing").astype(str)
    tier_options = sorted(tier_values.unique().tolist())
    selected_priorities = st.sidebar.multiselect(
        "Filter by priority",
        options=PRIORITY_ORDER,
        default=PRIORITY_ORDER,
    )
    selected_categories = st.sidebar.multiselect(
        "Filter by category",
        options=CATEGORY_ORDER,
        default=CATEGORY_ORDER,
    )
    selected_tiers = st.sidebar.multiselect(
        "Filter by customer tier",
        options=tier_options,
        default=tier_options,
    )

    filter_mask = (
        triaged_tickets["priority"].isin(selected_priorities)
        & triaged_tickets["category"].isin(selected_categories)
        & tier_values.isin(selected_tiers)
    )
    filtered_tickets = sort_triage_rows(triaged_tickets.loc[filter_mask])
    assert_enterprise_p1_ordering(filtered_tickets)

    st.subheader("Triage metrics")
    st.caption(
        f"Metrics reflect current filters; {len(triaged_tickets)} ticket(s) "
        "were triaged in this run."
    )
    priority_counts = filtered_tickets["priority"].value_counts().reindex(
        PRIORITY_ORDER,
        fill_value=0,
    )
    priority_metrics = st.columns(len(PRIORITY_ORDER) + 1)
    priority_metrics[0].metric("Total triaged", len(filtered_tickets))
    for metric_column, (priority, count) in zip(
        priority_metrics[1:],
        priority_counts.items(),
    ):
        metric_column.metric(priority, int(count))

    category_counts = filtered_tickets["category"].value_counts().reindex(
        CATEGORY_ORDER,
        fill_value=0,
    )
    category_metrics = st.columns(len(CATEGORY_ORDER))
    for metric_column, (category, count) in zip(
        category_metrics,
        category_counts.items(),
    ):
        metric_column.metric(category, int(count))

    display_table = filtered_tickets.loc[:, TRIAGE_DISPLAY_COLUMNS]
    styled_table = display_table.style.apply(
        lambda row: (
            ["background-color: #fff3cd; font-weight: bold"] * len(row)
            if bool(filtered_tickets.loc[row.name, "is_enterprise_p1"])
            else [""] * len(row)
        ),
        axis=1,
    )
    st.subheader("Triaged tickets")
    st.dataframe(styled_table, width="stretch")
    st.download_button(
        "Download triaged tickets",
        data=display_table.to_csv(index=False).encode("utf-8"),
        file_name="triaged_tickets.csv",
        mime="text/csv",
    )
