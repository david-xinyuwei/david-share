"""Container entry of the hosted edition's image. One image, two roles, chosen by STUDIO_ROLE:

  (unset)  the Microsoft Foundry hosted agent: agent_main.py, port 8088 (the platform sets PORT)
  front    the web front on Azure Container Apps: front_main.py, port STUDIO_FRONT_PORT (default 8080)
"""
import os

if os.getenv("STUDIO_ROLE") == "front":
    import uvicorn

    # TLS ends at the Container Apps ingress, which sends X-Forwarded-Proto: the session cookie is then marked Secure.
    uvicorn.run("front_main:app", host="0.0.0.0", port=int(os.getenv("STUDIO_FRONT_PORT", "8080")), server_header=False,
                proxy_headers=True, forwarded_allow_ips="*")
else:
    import agent_main

    agent_main.main()
