# Notice

- **The measured data** under `results/` comes from one run by the author on 28 November 2026, in one Microsoft Foundry project in Sweden Central, called from one Windows PC. The rows hold times, HTTP status codes, the service's latency headers, the agents' answers and the commands the harness agent ran. Session, conversation, response, call and request IDs, sandbox host names and subscription paths were removed by `scripts/publish_rows.py`; `scripts/analyze.py` gives the same `results/summary.json` from these public rows.
- **The probe agent** (`agents/echo_state/`) and the scripts under `scripts/` are the author's.
- **Microsoft's BRK240 sample is not copied into this repository.** `scripts/get_brk240.ps1` fetches the Deal Economics agent of [microsoft/ignite26-BRK240-build-and-scale-the-next-generation-of-ai-agents-in-microsoft-foundry](https://github.com/microsoft/ignite26-BRK240-build-and-scale-the-next-generation-of-ai-agents-in-microsoft-foundry) at commit `6e62b97599969a24d566557f6ffac467250e6076` and adds two package lines to its `requirements.txt`. `scripts/harness_setup.py` contains instructions and an OpenAPI description adapted from that repository's `src/deal-desk/instructions.md` and `src/deal-desk/azure.yaml`, and `scripts/harness_setup.py` uploads the skills `pricing-policy` and `counterproposal` from `src/deal-desk/skills/`. That repository is published under the MIT License:

  > MIT License
  >
  > Copyright (c) Microsoft Corporation.
  >
  > Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:
  >
  > The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
  >
  > THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

  The Deal Economics answers in `results/rows/` are about Caldova and Northwind, the fictitious companies of that sample.
- **Two pictures are Microsoft's:** `images/official_BRK243_slide8.png` is slide 8 of the Ignite 2026 session BRK243, exported whole and unchanged from the deck that the [session page](https://ignite.microsoft.com/en-US/sessions/BRK243) offers for download; `images/official_BRK240_recording_23m44s.png` is an unchanged frame of the public recording of the Ignite 2026 session [BRK240](https://ignite.microsoft.com/en-US/sessions/BRK240). They are shown as the vendor's own description of what this test measured. `images/SOURCES.json` lists their addresses and SHA-256.
- **The screenshots** (`images/ui_*.png`) are real pictures of the Microsoft Foundry portal, taken by the author during this run. Each was cropped, and grey boxes cover session, conversation and response IDs; nothing else was changed. `images/SOURCES.json` lists each one with the SHA-256 of its original, the crop and what the boxes cover.
- **The charts and the test-setup diagram** (`images/cold-start-*.png`, `images/latency-breakdown-*.png`, `images/test-topology-*.png`) are original explanatory figures by the author, not official Microsoft diagrams. Their numbers are read from `results/summary.json`.
- **Microsoft Azure architecture icons** are used unmodified in the test-setup diagram, under the terms on Microsoft's [icon page](https://learn.microsoft.com/azure/architecture/icons/): "Microsoft permits the use of these icons in architectural diagrams, training materials, or documentation."
- **Quotations from Microsoft Learn and from the Ignite recordings** are short passages of the pages and captions they link to, as read on 28 November 2026.
- **Microsoft Foundry, Azure, Microsoft Copilot and Microsoft Agent Framework** are products of Microsoft. This repository is the author's own test and is not a statement by Microsoft about those products.
