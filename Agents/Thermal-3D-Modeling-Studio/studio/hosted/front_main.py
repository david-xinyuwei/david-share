"""Web front entry of the hosted-agent edition: app.py unchanged, with the gateway that sends live routes to the agent.

Run as:  python -m uvicorn front_main:app --host 0.0.0.0 --port 8080 --no-server-header --proxy-headers --forwarded-allow-ips=*
"""
import app as studio
import gateway

gateway.install(studio)
app = studio.app
