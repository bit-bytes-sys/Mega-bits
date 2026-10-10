# Project Rules & Guidelines

1. **Schema & JSON Integrity**: Never rename a column or change the JSON shape without asking me first.
2. **Energy Savings Convention**: A positive saving means the home uses LESS energy. A negative saving means it uses MORE.
3. **LLM Scope**: The LLM never calculates anything. It only explains numbers that are already in the JSON.
4. **Missing Data Handling**: Missing data is never treated as zero. Use `None` or the word `unavailable` and add a warning.
5. **Reproducibility**: Use random seed 42 everywhere.
6. **Constant Attribution**: Every constant (factor, percentage, efficiency) gets a comment with its source link or the word `ASSUMPTION`. Never invent a source or a link. If unsure, write `SOURCE NEEDED`.
7. **Scope Discipline**: Only edit files in the folders I name in each request.
8. **Testing Honesty**: Write tests for what you build, run them, and tell me honestly if any fail. Never change a test only to make it pass without telling me.
9. **Code Simplicity**: Keep code simple with short comments.
10. **Estimates vs. Guarantees**: Label all savings and value figures as estimates, not guarantees.
