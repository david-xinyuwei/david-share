# AI Agents

Projects on building, hosting and operating AI agents, and on the models, APIs and gateways they call. Most run on Microsoft Foundry and Azure. Each folder is a self-contained project with its own README.

[Back to the main page](../README.md)

- [Build, host and operate agents on Microsoft Foundry](#build-host-and-operate-agents-on-microsoft-foundry)
- [Agent applications and frameworks](#agent-applications-and-frameworks)
- [Voice agents](#voice-agents)
- [Models, APIs and gateways on Azure](#models-apis-and-gateways-on-azure)
- [Retrieval, evaluation and safety](#retrieval-evaluation-and-safety)
- [Removed or merged](#removed-or-merged)

## Build, host and operate agents on Microsoft Foundry

| Project | What it covers |
|---|---|
| [Copilot-Harness-LangGraph-ACA-Sandbox](Copilot-Harness-LangGraph-ACA-Sandbox/) | A LangGraph agent with the Microsoft Copilot harness in its own process and every command of the harness in a sandbox, in two setups. In Azure: the harness's one tool, bash, runs each command in an Azure Container Apps sandbox that holds no agent, no model credential and no identity, and both models are Foundry deployments called with your Microsoft Entra sign-in and no key; Bicep and one script per step deploy, check, test and remove it, and a variant lets Microsoft Foundry host the harness. On one PC: a local model on llama.cpp and the Copilot runtime's own command sandbox, set up, checked and removed by three shell scripts with no Azure resource; includes offline tests |
| [Foundry-Copilot-Harness-LangGraph-A2A](Foundry-Copilot-Harness-LangGraph-A2A/) | A Microsoft Foundry prompt agent on the Copilot harness calls an existing LangGraph agent over A2A 1.0: Bicep and one script per step deploy the harness agent, the RemoteA2A connection and the LangGraph agent on Azure Container Apps, check one real turn end to end and remove everything; includes the portal trace of a turn and offline tests |
| [Foundry-Hosted-Agent-Cold-Start-and-Copilot-Harness](Foundry-Hosted-Agent-Cold-Start-and-Copilot-Harness/) | Microsoft Foundry hosted agents and the Copilot harness measured in Sweden Central: cold start with and without memory snapshots, where the start time goes, what a session keeps after idle, and a harness agent calling a hosted agent; includes the measurement scripts, the records and offline tests |
| [ACA-Sandboxes-Performance](ACA-Sandboxes-Performance/) | Azure Container Apps Sandboxes measured from the caller's side in East Asia: new sandbox, Memory and Disk stop and resume, fork from a memory snapshot, a burst of 1,000 in one group and wake on HTTP; includes the measurement scripts, the records and offline tests |
| [Foundry-Hosted-Agent-vs-ACA-Sandboxes](Foundry-Hosted-Agent-vs-ACA-Sandboxes/) | The same container as a Microsoft Foundry hosted agent and in Azure Container Apps Sandboxes, measured side by side in Sweden Central: start, stop and wake times, commands, requests and files, 50 new instances at once, what happens to a running job after a crash, a stop or an idle period, and which operations the portal, the Python SDK, the command line and REST offer; includes the scripts that set up, measure, compare and remove everything, the records of two runs and offline tests |
| [Foundry-Agent-Lifecycle-Build-Deploy-Operate](Foundry-Agent-Lifecycle-Build-Deploy-Operate/) | The agent lifecycle announced at Build 2026: build locally with any framework, deploy as a hosted agent, operate with tracing and evaluation |
| [Azure-Agent-Sandbox-Hosting](Azure-Agent-Sandbox-Hosting/) | Five ways to host an agent sandbox on Azure: ACA Sandboxes, Foundry hosted agent, AKS + agent-sandbox, BYO-AKS and E2B on an Azure VM |
| [AI-Foundry-Agent-VNET-Deployment](AI-Foundry-Agent-VNET-Deployment/) | Foundry Agent Service with a bring-your-own VNET: deployment scripts, verification tools and the scope of network isolation |
| [Azure-Agent-Skills-In-Action](Azure-Agent-Skills-In-Action/) | Evidence-first review of the Agent Skills ecosystem, using Azure as the live test bed |
| [Hyperlight-MXC-Sandbox-Landscape](Hyperlight-MXC-Sandbox-Landscape/) | Hyperlight and MXC, the Windows agent trust platform from Build 2026, with Windows smoke-test results |

## Agent applications and frameworks

| Project | What it covers |
|---|---|
| [Thermal-3D-Modeling-Studio](Thermal-3D-Modeling-Studio/) | Azure OpenAI GPT-6.3 Astra writes a three.js concept model or a CadQuery script, OpenCascade turns the script into a STEP solid, and the studio checks and repairs each result before it hands it over; includes scripted Azure deployment and tests |
| [Meeting-Agent](Meeting-Agent/) | Provider-neutral meeting pipeline with Azure OpenAI structured analysis, traceable artifacts and human-controlled New Outlook drafts |
| [M365-Morning-Sweep](M365-Morning-Sweep/) | Executive-assistant agent: Microsoft Graph and Azure OpenAI briefings of M365 email, calendar and chat with a live dashboard |
| [NemoClaw-on-Azure](NemoClaw-on-Azure/) | NemoClaw on an Azure Linux VM: deployment guide, Azure OpenAI integration and security features |

## Voice agents

| Project | What it covers |
|---|---|
| [GPT-Live-1.1-vs-GPT-Live-1-on-Foundry](GPT-Live-1.1-vs-GPT-Live-1-on-Foundry/) | gpt-live-1.1 (preview) and gpt-live-1 on Microsoft Foundry, the same audio sent to both at the same moment: what OpenAI says gpt-live-1.1 does better, tested statement by statement in three rounds (gpt-live-1.1 better at transcribing real speakers and at pronunciation; about equal in accent, one voice across languages, letters and numbers and delegation in plain language; gpt-live-1 slightly ahead, not significantly, in completing a task and following instructions; standby not available on Foundry), and what changes when you switch: voice names, 10 languages, delegation, backend tools, billing, a full-duplex call, an interruption test and two planned retests; includes the scripts, the records, 30 videos with sound that play on the page, 100 audio clips and offline tests |
| [Voice-Live-API-AIPC](Voice-Live-API-AIPC/) | Windows AI PC voice agent: the Voice Live API plus 24 local tools for conversation, camera perception, desktop control, information lookup and allowlisted email |
| [StackChan-Azure-Voice-Assistant](StackChan-Azure-Voice-Assistant/) | Azure backend that turns the StackChan ESP32-S3 desktop robot, on stock firmware, into a voice assistant (demo only) |

For the Voice Live building blocks (speech recognition, models and voices), see the [Azure Voice Live component reference](../Multimodal-Models/Speech-Models-on-Azure/Azure-Voice-Live/).

## Models, APIs and gateways on Azure

| Project | What it covers |
|---|---|
| [Foundry-Model-Router](Foundry-Model-Router/) | Microsoft Foundry model router (Ignite 2026) measured against Microsoft Learn: the Responses API with turns and tools, Auto without a deployment, routed requests moving onto your own deployment, and the Messages API with Claude; one script per step, the raw responses and offline tests |
| [Foundry-Local-First-Router](Foundry-Local-First-Router/) | Local-first model routing on a PC: d3.1-nano judges each question, Qwen3.5-4B in Foundry Local answers the easy ones and gpt-6-sol in Microsoft Foundry the hard ones; measured in English and Chinese on 48 questions, with six selectors compared; includes setup scripts, the raw answers and offline tests |
| [Azure-AI-Gateway](Azure-AI-Gateway/) | Azure AI Gateway (Ignite 2026) measured with 13 of Microsoft's official labs: alias weights and priority, model selection per prompt (preview), token limits and cost budgets per caller, failover, content safety, MCP federation and tool controls, Microsoft Entra roles per alias, OpenTelemetry and a Foundry project connection; one script per step, the raw responses and offline tests |
| [Foundry-Cost-Management-and-Cost-Controls](Foundry-Cost-Management-and-Cost-Controls/) | Microsoft Foundry cost management measured in Sweden Central: the Cost page against the bill, the THR979 estimate against the bill, and cost controls (preview) that alert and block at a daily budget; includes the scripts, the records and offline tests |
| [Foundry-Model-Training-and-Inference](Foundry-Model-Training-and-Inference/) | Qwen3.8-27B LoRA on Microsoft Foundry: train the adapter with Managed Training or Programmed Training and serve it on Managed compute; includes Bicep and Python deployment scripts, a base-versus-adapter comparison and offline tests |
| [Model-And-Router-Benchmark](Model-And-Router-Benchmark/) | Three candidate models and Model Router measured for a latency-sensitive assistant across reasoning effort, API path and deployment capacity |
| [Claude-Foundry-LiteLLM-Performance](Claude-Foundry-LiteLLM-Performance/) | Claude Opus, Sonnet and Haiku 5.5 on Microsoft Foundry: thinking, effort, prompt caching, latency and coding accuracy |
| [AOAI-Model-Migration-Benchmark](AOAI-Model-Migration-Benchmark/) | Migrating a low-latency assistant from gpt-4o-mini to newer model families: benchmark and PTU traffic management |
| [Azure-Context-Cache-E2E-Validation](Azure-Context-Cache-E2E-Validation/) | Fail-closed validation of the Azure Context Cache quickstart with real cached-token evidence |
| [Fireworks-on-Azure-Foundry](Fireworks-on-Azure-Foundry/) | Open-weight models on Microsoft Foundry through Fireworks: catalog deployments, bring-your-own-weights upload and benchmarks against Azure-native serving |

## Retrieval, evaluation and safety

| Project | What it covers |
|---|---|
| [Work-IQ-MCP-Raw-Data-Limits](Work-IQ-MCP-Raw-Data-Limits/) | Work IQ MCP read tools measured in a Microsoft 365 tenant: what `retrieve`, `fetch` and `fetch_blob` return, where each one stops, and how that compares with the limits on Microsoft Learn; includes the measurement scripts, the dataset and offline tests |
| [Foundry-IQ](Foundry-IQ/) | Foundry IQ knowledge retrieval with Azure AI Search for agentic RAG |

## Removed or merged

On 7 December 2026 these folders were removed so that each topic has one maintained project. "Last version" opens the folder as it was before the change.

| Folder | What it covered | Where it is now |
|---|---|---|
| A2A-Demo | Minimal end-to-end demo of A2A-compatible micro-agents cooperating | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Agents/A2A-Demo); see [Foundry-Copilot-Harness-LangGraph-A2A](Foundry-Copilot-Harness-LangGraph-A2A/) |
| Agent-Design-Practice | Agent design practices for speed, cost and reliability | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Agents/Agent-Design-Practice) |
| Azure-MCP-Solution | Hands-on guide to using and integrating MCP servers | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Agents/Azure-MCP-Solution); see [Work-IQ-MCP-Raw-Data-Limits](Work-IQ-MCP-Raw-Data-Limits/) |
| AzureOpenAI-HA | Azure OpenAI failover with custom scripts; for the gateway approach, | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Agents/AzureOpenAI-HA); see [Azure-AI-Gateway](Azure-AI-Gateway/) |
| Best-practices-for-MaaS-and-SLM | Running Phi-3 small language models on mobile devices, with MaaS practices | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Agents/Best-practices-for-MaaS-and-SLM) |
| Content-Safety-with-Flux-Image-Generation | Moved notice for Content-Safety-with-Flux-Image-Generation | Moved notice removed; the content is in [Content-Safety-with-Flux-Image-Generation](../Multimodal-Models/Content-Safety-with-Flux-Image-Generation/) |
| Dify-With-AI-Search | Dify with Azure AI Search | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Agents/Dify-With-AI-Search); see [Foundry-IQ](Foundry-IQ/) |
| Foundry-Local | Foundry Local installation and verification on Windows with Open WebUI | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Agents/Foundry-Local); see [AIPC-Hybrid-Agent-Framework-Evaluation](Hyperlight-MXC-Sandbox-Landscape/AIPC-Hybrid-Agent-Framework-Evaluation/) |
| Magentic-One | Multi-agent tests with Magentic-One | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Agents/Magentic-One) |
| OLM-benchmark-evaluation | Online LLM benchmark evaluation inspired by optimum-benchmark | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Agents/OLM-benchmark-evaluation) |
| Perplexity-test | Perplexity measurement for evaluating LLMs | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Agents/Perplexity-test) |
| Phi-RAG | RAG with Phi-2/Phi-3, LlamaIndex and ChromaDB | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Agents/Phi-RAG); see [Foundry-IQ](Foundry-IQ/) |
| Prompt-Engineer-Examples | Prompt engineering techniques with examples | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Agents/Prompt-Engineer-Examples) |
| RAG-Best-Practice | RAG with GPT-4 and Azure AI Search | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Agents/RAG-Best-Practice); see [Foundry-IQ](Foundry-IQ/) |
| Reasoning-CoT | o1-style reasoning and chain-of-thought training methods | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Agents/Reasoning-CoT) |
| Reducing-LLM-Hallucinations | Moved notice for LLM-Hallucinations-Analysis-and-Mitigation | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Deep-Learning/LLM-Hallucinations-Analysis-and-Mitigation) |
| Use-GPT4-as-Translator | GPT-4 translation quality comparison | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Agents/Use-GPT4-as-Translator) |
| Web-Agent | NLWeb conversational endpoints backed by Azure AI Search | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Agents/Web-Agent) |
| graphrag | Microsoft GraphRAG configuration and validation | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Agents/graphrag); see [Foundry-IQ](Foundry-IQ/) |
| AOAI-APIM-Gateway-LoadBalancing | Multi-region Azure OpenAI load balancing with the APIM AI Gateway: priority and weight routing, circuit breaker, backend pool | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Agents/AOAI-APIM-Gateway-LoadBalancing); see [Azure-AI-Gateway](Azure-AI-Gateway/) |
| AOAI-GPT5-ResponseAPI | Azure OpenAI GPT-5 Responses API with chain-of-thought reuse and cost analysis | Removed; [last version](https://github.com/david-xinyuwei/david-share/tree/b74defc3d0d576fa6a51c5ed3f79ea9338c91191/Agents/AOAI-GPT5-ResponseAPI); see [Foundry-Model-Router](Foundry-Model-Router/) |
| 5-ways-chunking | Five chunking methods for RAG: principles and code | Merged into [Foundry-IQ](Foundry-IQ/) as [5-ways-chunking/](Foundry-IQ/5-ways-chunking/) |
| AI-Agent-Private-Endpoint | Step-by-step network hardening of a Foundry project with private endpoints | Merged into [AI-Foundry-Agent-VNET-Deployment](AI-Foundry-Agent-VNET-Deployment/) as [AI-Agent-Private-Endpoint/](AI-Foundry-Agent-VNET-Deployment/AI-Agent-Private-Endpoint/) |
| AI-Content-Safety | Azure AI Content Safety for text, image and video moderation | Merged into [Content-Safety-with-Flux-Image-Generation](../Multimodal-Models/Content-Safety-with-Flux-Image-Generation/) as [AI-Content-Safety/](../Multimodal-Models/Content-Safety-with-Flux-Image-Generation/AI-Content-Safety/) |
| AOAI-Priority-Processing-Benchmark | Standard vs Priority Processing pay-as-you-go: measured token generation speed | Merged into [AOAI-Model-Migration-Benchmark](AOAI-Model-Migration-Benchmark/) as [AOAI-Priority-Processing-Benchmark/](AOAI-Model-Migration-Benchmark/AOAI-Priority-Processing-Benchmark/) |
| gpt4o-to-gpt51-migration | Raw results of an earlier GPT-4o vs GPT-5.1 comparison: 7 scenarios, 5 runs each (January 2026) | Merged into [AOAI-Model-Migration-Benchmark](AOAI-Model-Migration-Benchmark/) as [gpt4o-to-gpt51-migration/](AOAI-Model-Migration-Benchmark/gpt4o-to-gpt51-migration/) |
| Fireworks-GLM51-Prompt-Cache-on-Azure | Which prompt and request settings raise the Fireworks GLM-5.1 prompt-cache hit rate, by how much, and the evidence behind it | Merged into [Fireworks-on-Azure-Foundry](Fireworks-on-Azure-Foundry/) as [Fireworks-GLM51-Prompt-Cache-on-Azure/](Fireworks-on-Azure-Foundry/Fireworks-GLM51-Prompt-Cache-on-Azure/) |
| Foundry-Agent-ModelOps-Governance | One operational plane for the models behind agents: improve, deploy, call, monitor and attribute cost | Merged into [Foundry-Agent-Lifecycle-Build-Deploy-Operate](Foundry-Agent-Lifecycle-Build-Deploy-Operate/) as [Foundry-Agent-ModelOps-Governance/](Foundry-Agent-Lifecycle-Build-Deploy-Operate/Foundry-Agent-ModelOps-Governance/) |
| Pi-Agent-OpenClaw-Architecture | Architecture of Pi, a minimalist coding agent, and OpenClaw, the personal assistant built on it | Merged into [NemoClaw-on-Azure](NemoClaw-on-Azure/) as [Pi-Agent-OpenClaw-Architecture/](NemoClaw-on-Azure/Pi-Agent-OpenClaw-Architecture/) |
| Voice-Live-Agent | Chinese-language desktop voice agent on the Voice Live API; its tools run on the user's PC, and three connection modes can be compared side by side | Removed: an earlier version of [Voice-Live-API-AIPC](Voice-Live-API-AIPC/), which holds 37 of its 40 files under the same paths; [last version](https://github.com/david-xinyuwei/david-share/tree/2daee2fbd4901d4f45f436f42bb2d133be5caa60/Agents/Voice-Live-Agent) |
| Microsoft-Agent-Framework | Microsoft Agent Framework workflows: a human-in-the-loop pipeline and MagenticBuilder orchestration | Removed: its samples import eight names that agent-framework-core 1.26.0 no longer has, and its requirements.txt lists standard-library modules; [last version](https://github.com/david-xinyuwei/david-share/tree/2daee2fbd4901d4f45f436f42bb2d133be5caa60/Agents/Microsoft-Agent-Framework) |
| Deep-Research-Usage | Azure Deep Research setup with service principal authentication and multi-turn conversations | Removed: its script needs the classic agents API that azure-ai-projects 2.x removed and DeepResearchTool, which azure-ai-agents 1.1.0 lacks; [last version](https://github.com/david-xinyuwei/david-share/tree/2daee2fbd4901d4f45f436f42bb2d133be5caa60/Agents/Deep-Research-Usage) |
| LLM-Judgment | Using LLMs as judges to evaluate other LLMs | Merged into [DL-Algorithm-Insights/Correctness-Training-And-Evaluation](../DL-Algorithm-Insights/Correctness-Training-And-Evaluation/) as [LLM-Judgment/](../DL-Algorithm-Insights/Correctness-Training-And-Evaluation/LLM-Judgment/) |
| Foundry-Hosted-Agent-Toolbox-Demo | Hosted agent with Toolbox, Memory and Skills: a recorded walkthrough of building, testing, evaluating, tracing and governing the agent | Merged into [Foundry-Agent-Lifecycle-Build-Deploy-Operate](Foundry-Agent-Lifecycle-Build-Deploy-Operate/) as [Foundry-Hosted-Agent-Toolbox-Demo/](Foundry-Agent-Lifecycle-Build-Deploy-Operate/Foundry-Hosted-Agent-Toolbox-Demo/) |
| Foundry-Long-Running-Agent-Resilience | Recovering a hosted agent after process loss: 8 of 8 measured interruption-recovery scenarios and the client reattach contract | Merged into [Foundry-Agent-Lifecycle-Build-Deploy-Operate](Foundry-Agent-Lifecycle-Build-Deploy-Operate/) as [Foundry-Long-Running-Agent-Resilience/](Foundry-Agent-Lifecycle-Build-Deploy-Operate/Foundry-Long-Running-Agent-Resilience/) |
| Foundry-Agent-Service-Image-Size-Limit | Inline base64 image limit on the Foundry Agent Service project endpoint, compared with the Azure OpenAI endpoint | Merged into [Foundry-Agent-Lifecycle-Build-Deploy-Operate](Foundry-Agent-Lifecycle-Build-Deploy-Operate/) as [Foundry-Agent-Service-Image-Size-Limit/](Foundry-Agent-Lifecycle-Build-Deploy-Operate/Foundry-Agent-Service-Image-Size-Limit/) |
| AIPC-Hybrid-Agent-Framework-Evaluation | Two paths to Windows-native local agent execution on an AI PC: an Agent Framework loop versus MXC with a runtime backend | Merged into [Hyperlight-MXC-Sandbox-Landscape](Hyperlight-MXC-Sandbox-Landscape/) as [AIPC-Hybrid-Agent-Framework-Evaluation/](Hyperlight-MXC-Sandbox-Landscape/AIPC-Hybrid-Agent-Framework-Evaluation/) |
