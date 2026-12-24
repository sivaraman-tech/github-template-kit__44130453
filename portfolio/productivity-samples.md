# AI for Productivity — Work Samples

These are portfolio demonstrations. The email and slide outline are sample drafts, not messages sent or presentations delivered.

## 1. Technical document summary

**Source used for this sample:** The AI-04 Support Ticket Triage Assistant project documentation in this repository.

**Summary**
- **Purpose:** Help a support team review incoming tickets by suggesting a category, priority, reason, and first response.
- **Workflow:** A CSV is validated and previewed in Streamlit. Selected ticket fields are sent to a Groq-hosted language model.
- **Output control:** The application validates JSON structure, allowed categories and priority labels, and reply length.
- **Operational safeguards:** Requests are rate-limited; failed results can be retried; successful results are retained; model-generated replies are checked for risky promises.
- **Human oversight:** Classifications are suggestions. Enterprise P1 escalation is handled deterministically and tickets are not automatically closed.
- **Limitations:** Model quality depends on the configured model and live API availability. A local test or mocked response does not prove live classification quality.

## 2. Professional email draft

**Scenario:** Asking a recruiter about an embedded systems internship.

**Subject:** Inquiry About Embedded Systems Internship Opportunities

Dear [Recruiter's Name],

I am a third-year Electronics and Communication Engineering student at Sathyabama Institute of Science and Technology, Chennai. I am interested in gaining practical experience in embedded systems and would like to know whether your team is currently considering undergraduate interns.

Could you please share the eligibility criteria and application process for any available opportunities?

Thank you for your time.

Regards,  
Siva Raman  
B.E. Electronics and Communication Engineering  
[Phone] | [LinkedIn] | [GitHub]

## 3. Slide presentation outline

**Title: AI-04 — Support Ticket Triage Assistant**

1. **Problem statement**
   - Support teams receive tickets across channels.
   - Manual review can delay prioritization and routing.

2. **Project objective**
   - Build an AI-assisted workflow for ticket categorization and prioritization.
   - Keep a human reviewer in control.

3. **System architecture**
   - CSV input → Pandas validation → Streamlit interface → Groq LLM → JSON validation → results table.

4. **AI workflow**
   - Send only necessary ticket fields.
   - Use a constrained prompt and structured JSON response.
   - Validate categories, priority labels, and reply content.

5. **Reliability and safety**
   - Rate limiting and bounded retries.
   - Failed-ticket retry without overwriting successful results.
   - Human review; no automatic ticket closure.

6. **Testing and limitations**
   - Present only test outcomes actually recorded in the test log.
   - Distinguish mocked tests from live model checks.
   - Discuss API-key configuration and model dependency.

7. **Future improvements**
   - Evaluate classification quality on a labelled dataset.
   - Add reviewer feedback and confusion-matrix reporting.
   - Improve monitoring, logging, and deployment configuration.

## 4. What AI contributed
AI is useful for producing a first draft, organizing technical material, and suggesting test cases. Human review remains necessary for correctness, privacy, factual claims, and final decisions.
