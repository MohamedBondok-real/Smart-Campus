# Architecture

## Request flow
1. Student selects the applicable regulation (2019 or 2023).
2. Frontend sends the question and regulation version to FastAPI.
3. Backend validates the version and queries only that version's document collection.
4. Retrieval returns passages with document identity and page metadata.
5. The answer layer may answer only from retrieved evidence; otherwise it returns an explicit unverified response.
6. The interface displays the answer and its source references.

## Planned services
- Coordinator: routes the request and enforces the selected regulation version.
- Student context: stores only the minimum non-sensitive academic context required.
- Knowledge retrieval: searches the 2019 or 2023 collection independently.
- Procedure planner: turns supported guidance into student checklist steps.
- Verification: checks that each factual claim is supported by retrieved passages.

## Safety and correctness
- Do not infer a student's regulation from their year alone unless an official mapping is verified.
- Never combine 2019 and 2023 passages in one answer.
- If the student has not selected a version, ask them to select it.
- If documents conflict, are incomplete, or have unknown effective dates, disclose that limitation.
- No autonomous registration, payment, or official academic decision actions.
