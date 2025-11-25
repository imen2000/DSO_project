import requests
#from fastapi import Exception , Depends ,status
#from fastapi.responses import JSONResponse
import os
import json
import time
import csv
import pandas as pd
from io import StringIO
from datetime import datetime
import pytz
import requests
from datetime import datetime,  timedelta



entities_consumption_path= "data/entity_consumption.csv"
entities_consumption= pd.read_csv(entities_consumption_path)
output_file = "data/rte_data_spain.xlsx"

def getFromEntityData(entityID,type_entity,startTime,endTime):
    
    try:

        external_api_url = f"https://masterpiece.odins.es:443/temporal/entities/{entityID}/type/{type_entity}/time/{startTime}/endTime/{endTime}/attrs/numValue"
    
        
        
        # Call the external API
        response = requests.get(
            f"{external_api_url}",
            headers={'x-auth-token': '{AuthZToken}'},
        )

        response.raise_for_status()  # Raise an error for bad responses       
        return response.json(),response.status_code
    except requests.RequestException as e:
        if e.response and e.response.status_code == 404:
            print(f"Data not found for entity {entityID}, skipping.")
            return None, 404  # Retourne None si pas de données
        print(f"Error fetching data: {e}")
        return None, None  # Retourne None en cas d'autre erreur


def json_to_df(liste_dict,df):
    
    #global df
    df_columns = []
    # Parcourir chaque dictionnaire dans la liste
    for e in liste_dict:
        df_columns = []
        row = {}

        for k, v in e.items():
            if isinstance(v, list):
                # Appeler récursivement json_to_df pour les listes
                json_to_df(v)
            elif isinstance(v, dict):
                # Appeler récursivement json_to_df pour les dictionnaires
                json_to_df([v])
            else:
                # Ajouter les clés et valeurs aux colonnes et lignes respectivement
                if k in df_columns :
                  df[k] = v
                else:
                  df_columns.append(k)
                  row[k] = v
                  #df = pd.concat([df, pd.DataFrame([[v]], columns=[k])], axis=1)
                  #print(df_columns)


        # Ajouter les lignes au DataFrame
        if row:
          df = pd.concat([df, pd.DataFrame([row], columns=df_columns)], ignore_index=False)
    return df

def fetch_and_update_spain_data(output_file, entities_consumption):
    df_global = pd.DataFrame()  # DataFrame global qui va accumuler les résultats

    for id in entities_consumption['asset_id']:
        print("************** id ************", id)
        
        try:
            type_entity = entities_consumption.loc[entities_consumption['asset_id'] == id, 'type'].values[0]
            entity_url = entities_consumption.loc[entities_consumption['asset_id'] == id, 'entity'].values[0]
            
            if pd.isna(type_entity) or pd.isna(entity_url):
                continue
            
            time_zone = "Europe/Madrid"  # Remplacer par `time_zone_keyword` si nécessaire
            x = datetime.now(tz=pytz.timezone(time_zone))
            
            thirty_six_hours_before = x - timedelta(hours=48)
            startTime = thirty_six_hours_before.strftime('%Y-%m-%dT%H:%M:%SZ')
            timestamp = x.strftime('%Y-%m-%dT%H:%M:%SZ')

            # Récupérer les données de l'entité
            data, response_status = getFromEntityData(entity_url, type_entity, startTime, timestamp)
            
            if response_status == 200 and data:
                try:
                    # Conversion des données en DataFrame
                    df = json_to_df(data['numValue'], pd.DataFrame())
                    

                    # Conversion de la colonne `observedAt` en datetime
                    df['pd'] = pd.to_datetime(df['observedAt'], errors="coerce")

                    # Reformater pour avoir des timestamps à 00:00:00
                    df['pd'] = df['pd'].dt.strftime('%Y-%m-%d %H:%M:%S')
                    df.rename(columns={'value': 'power'}, inplace=True)

                    # Convertir `pd` en datetime et supprimer les doublons
                    df['pd'] = pd.to_datetime(df['pd'])
                    df.drop_duplicates(keep='first', inplace=True)
                    
                    df = df[df['power'] <= 10000]
                    # Grouper par intervalles de 30 minutes
                    df["group"] = df["pd"].dt.floor("30min")
                    df_grouped = df.groupby("group", as_index=False).agg({"power": "sum"})

                    # Ajouter les résultats au DataFrame global
                    df_global = pd.concat([df_global, df_grouped], ignore_index=True)
                    
                except Exception as e:
                    print("Erreur lors du traitement des données :", e)
        
        except Exception as e:
            print("Erreur dans la récupération de l'entité :", e)

    # Vérifier si des données ont été récupérées
    if not df_global.empty:
        # Regrouper à nouveau pour sommer `power` sur toutes les entités
        df_final = df_global.groupby("group", as_index=False).agg({"power": "sum"})

        # Ajouter les colonnes "Date" et "Heure"
        df_final["Date"] = df_final["group"].dt.strftime("%d/%m/%Y")
        df_final["Heure"] = df_final["group"].dt.strftime("%H:%M")

        # Pivot pour avoir une colonne par heure de la journée
        df_pivot = df_final.pivot(index="Date", columns="Heure", values="power").reset_index()

        # Ajouter la colonne "Type de données"
        df_pivot.insert(1, "Type de données", "Définitives")

        # Assurer que toutes les tranches horaires de 30 min sont présentes
        all_half_hours = [f"{h:02d}:{m:02d}" for h in range(24) for m in [0, 30]]
        df_pivot = df_pivot.drop_duplicates(subset=["Date"])
        df_pivot = df_pivot.set_index("Date").reindex(columns=["Type de données"] + all_half_hours).reset_index()

        # Trier par Date
        df_pivot = df_pivot.sort_values(by="Date", ascending=True)
        
        
        # Enregistrer dans un fichier Excel
        if os.path.exists(output_file):
            with pd.ExcelWriter(output_file, mode="a", engine="openpyxl", if_sheet_exists="overlay") as writer:
                df_pivot.to_excel(writer, index=False, sheet_name="Sheet1", header=True)
        else:
            df_pivot.to_excel(output_file, index=False, engine="openpyxl")

        print(f"File generated successfully: {output_file}")
    else:
        print("No data to save")

