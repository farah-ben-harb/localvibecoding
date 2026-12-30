"""Lancement local. Le portail ne démarre aucun autre service."""
import uvicorn

if __name__ == "__main__":
    uvicorn.run("portal.app:app", host="127.0.0.1", port=8765, proxy_headers=False,
                access_log=False, server_header=False, workers=1)
