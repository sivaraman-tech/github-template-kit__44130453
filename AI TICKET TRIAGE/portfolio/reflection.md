# Generative AI Learning Reflection

## What I learned
Through this portfolio, I learned that using a generative AI tool effectively requires more than writing a short instruction. A useful prompt supplies context, defines the task, sets constraints, and specifies the expected output. Structured output is especially important when an AI response is consumed by software.

The AI-04 Support Ticket Triage Assistant helped me connect prompt engineering with application development. I worked with a Streamlit interface, Python, Pandas, a Groq API integration, environment-based configuration, JSON validation, and rate limiting.

## Challenges
One important challenge was handling responses that may be malformed or incomplete. An application should not assume that a language model always follows the requested format. Validating the response before using it makes the workflow more robust.

Deployment configuration was another challenge. A local application can work with a locally configured environment variable while a hosted application fails if its secret is missing. The API key must be configured in the hosting platform and must never be committed to GitHub.

## Responsible use
AI-generated output can be inaccurate or overconfident. In the ticket triage project, the model's category and priority are recommendations for a human reviewer. The application validates outputs and avoids treating generated text as an authoritative business decision. Credentials and unnecessary customer data should not be exposed.

## What I would improve
- Build a labelled evaluation dataset and measure category accuracy, priority agreement, and invalid-output rate.
- Test prompts against normal, ambiguous, empty, and adversarial ticket examples.
- Record live model tests separately from mocked unit tests.
- Improve deployment monitoring and user-facing error messages.
- Add a human feedback loop to review and correct classifications.

## Conclusion
This work showed me how generative AI can support a practical software workflow when combined with conventional programming, validation, and human oversight. My next step is to improve the system through measurable testing rather than relying only on a prompt that appears to work.
