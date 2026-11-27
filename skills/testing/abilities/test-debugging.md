---
name: test-debugging
when: fix
---
Fix incorrect tests after failed tests or review.

### Steps
1. Read the error and find the failing assertion.
2. Find the matching rule in the requirements and design.
3. Work out the expected result from that rule.
4. If the assertion is wrong, change it. Do not repeat it unchanged.
5. If the test is correct, keep it.

### Output
- Return the complete test file in the required file format.
- Do not put Markdown code fences inside the file.

### Example
The design says divide raises ValueError when b is 0.
Wrong: expect divide(0, 0) to return 0.
Right: call divide(0, 0) inside assertRaises(ValueError).

### Avoid
- Removing or weakening correct tests just to pass.
- Guessing behaviour that the documents do not describe.
