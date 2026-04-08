# script simple pour lancer l'app argus d'un coup
import uvicorn
import webbrowser
import threading
import time

def ouvrir_navigateur():
    # attend 1.5 seconde que le serveur demarre et ouvre la page web
    time.sleep(1.5)
    webbrowser.open("http://localhost:8001")

if __name__ == "__main__":
    print("--------------------------------------------------")
    print(" Lancement de ARGUS Company Research UI on port 8001")
    print(" Ouverture du navigateur sur http://localhost:8001")
    print("--------------------------------------------------")
    
    # ouvrir la page automatiquement
    threading.Thread(target=ouvrir_navigateur, daemon=True).start()
    
    # demarrage du serveur web fastapi
    uvicorn.run("argus_company_research.api:app", host="127.0.0.1", port=8001, reload=True)
