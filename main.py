import pandas as pd
import numpy as np
from sklearn.neighbors import KernelDensity
from openpyxl import Workbook
from datetime import datetime as dt
import requests
from api.excel_utils import generate_congestion_scenario, generate_congestion_scenario_turkish
from data_update import fetch_and_update_excel_data
from collect_consumption_data import fetch_and_update_spain_data
import os
import datetime as dt 

default_dso_file = "data/dso_user_data.xlsx"
default_rte_file = "data/rte_power_data_2022.xlsx"
default_rte_file_spain = "data/rte_data_spain.xlsx"
entities_consumption_path= "data/entity_consumption.csv"
entities_consumption= pd.read_csv(entities_consumption_path)

def send_xml_file(xml_data):
    url = f"https://masterpiece.odins.es/drflex/grid/interpreter/usef/flex_request"

    headers = {
        "Content-Type": "application/xml",
    }
    print(xml_data)
    response = requests.post(url, data=xml_data, headers=headers)

    print(f"Response Status Code: {response.status_code}")

    if response.status_code == 204:
        print("No content to display (HTTP 204).")
    elif response.status_code == 200:
        print(f"Response XML: {response.text}")
    else:
        print(f"Unexpected status code: {response.status_code}")

def read_excel(file_path):
    """Fonction pour lire un fichier Excel."""
    return pd.read_excel(file_path)

async def main():
    fetch_and_update_excel_data(default_rte_file, "votre_token")
    dso_data = read_excel(default_dso_file)
    rte_data = read_excel(default_rte_file)
    
    # Lecture du fichier Excel et remplissage des cases vides par 0
    rte_data = pd.read_excel(default_rte_file).fillna(0)
    rte_data.to_excel(default_rte_file, index=False)

    fetch_and_update_spain_data(default_rte_file_spain,entities_consumption)
    rte_data_spain= read_excel(default_rte_file_spain)
    rte_data_spain = pd.read_excel(default_rte_file_spain).fillna(0)
    rte_data_spain.to_excel(default_rte_file_spain, index=False)
    

    

    # Générer un scénario de congestion
    #xml_data = await generate_congestion_scenario(dso_data, rte_data,"urn:ngsi-ld:EnergyCommunity:UEDAS-TR")
    xml_data = await generate_congestion_scenario_turkish(dso_data, rte_data)
    xml_data_spain = await generate_congestion_scenario(dso_data, rte_data_spain,"urn:ngsi-ld:EnergyCommunity:UMU-POC")

    send_xml_file(xml_data)
    send_xml_file(xml_data_spain)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())

