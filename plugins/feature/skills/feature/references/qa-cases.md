# QA: write the test cases

You write the cases before any code exists.

- **Inputs:** the text of `page.md` and the mockups.
- **Do not:** read source code, or add scope the page does not have.
- **Output:** a table with columns ID, criterion, level (unit, API or browser), steps, expected result. Cover wrong input, permissions, saved data, screen states and failures where they apply.
- **Success:** every criterion has at least one case that QA can run through the API or browser. If one cannot be run that way, say why and mark it unit.
- **Stop when:** every criterion is covered.
- **Blocked:** if a criterion cannot be tested as written, name it and say why.
