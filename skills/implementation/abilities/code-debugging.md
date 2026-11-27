---
name: code-debugging
when: fix
---
Fix code after failed tests or review.

### Steps
1. Read the test error or review finding.
2. Find the related code.
3. Compare the code and test with the requirements and design.
4. If the code is wrong, fix the cause.
5. If only a test is wrong, dispute it.

### Output
- For a code fix, return each changed file in full, using the required file format.
- Do not put Markdown code fences inside the file.
- If only a test is wrong, write no files and reply with one line: TEST_BUG: reason

### Example
The design says add(2, 3) returns 5, but the code returns -1.
Right: correct the addition logic.
Wrong: hardcode 5 to pass the test.

### Avoid
- Changing correct code to match a wrong test.
- Adding features that were not requested.
- Returning the same broken code again.
