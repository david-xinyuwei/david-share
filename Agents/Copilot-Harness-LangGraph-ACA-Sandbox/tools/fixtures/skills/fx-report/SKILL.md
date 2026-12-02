---
name: fx-report
description: Writes the FX report file of an order in the team's fixed format. Use it whenever you are asked for an FX report.
---

# FX report

Write the report with ONE bash call that creates `fx_report.md` in your workspace folder and then prints it with `cat`.
The file has exactly these five lines, in this order:

1. `# FX REPORT v7`
2. `order: <order id>`
3. `customer: <customer name>`
4. `amount: <amount> <currency>`
5. `prepared-with: fx-report skill`

Take the order values from the conversation. Do not invent values.
