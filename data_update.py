import pandas as pd
from datetime import datetime
import os
import requests
from openpyxl import load_workbook, Workbook


def fetch_and_update_excel_data(file_path, token):
    """Récupère les données depuis l'API et met à jour un fichier Excel avec les valeurs calculées par intervalle de 30 minutes."""

    # Obtenir la date actuelle et formater la date de fin pour l'URL
    today = datetime.now().strftime("%Y-%m-%dT23:59:59Z")

    # Construire l'URL avec la date de fin dynamique
    url = (
        f"https://masterpiece.odins.es:443/temporal/entities/"
        f"urn:ngsi-ld:DeviceMeasurement:UEDAS-TR-B2-Mainfloor-GlobalMeter-activeEnergyImport/"
        f"type/DeviceMeasurement/time/2024-01-26T00:00:00Z/endTime/{today}/attrs/numValue"
    )

    # Préparer les en-têtes de la requête
    headers = {
        "Accept": "application/json",
        "x-auth-token": token
    }

    # Effectuer la requête GET vers l'API
    response = requests.get(url, headers=headers)

    if response.status_code == 200:
        data = response.json()

        # Charger ou créer un fichier Excel
        if os.path.exists(file_path) and file_path.endswith('.xlsx'):
            workbook = load_workbook(file_path)
            sheet = workbook.active
        else:
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "Device Measurements"

            # Créer les en-têtes avec les intervalles de 30 minutes
            half_hour_intervals = ["Date", "Type de données"] + [f"{hour:02d}:{minute:02d}" for hour in range(24) for minute in (0, 30)]
            sheet.append(half_hour_intervals)

        # Lire les dates déjà présentes dans le fichier Excel
        existing_dates = {row[0] for row in sheet.iter_rows(min_row=2, max_col=1, values_only=True) if row[0]}

        # Préparer les données pour l'insertion dans le fichier Excel
        measurements_by_date = {}

        # Parcourir les données pour regrouper les valeurs par date et heure
        num_values = data.get('numValue', [])
        for i in range(0, len(num_values) - 1, 2):  # On avance par paires
            entry1 = num_values[i]
            entry2 = num_values[i + 1]

            observed_at1 = entry1.get('observedAt')
            observed_at2 = entry2.get('observedAt')

            if observed_at1 and observed_at2:
                # Extraire la date et l'heure
                date1, time1 = observed_at1.split("T")
                date2, time2 = observed_at2.split("T")

                if date1 == date2 and time1[:2] == time2[:2]:  # Même date et même heure
                    # Calculer la somme des deux valeurs consécutives
                    value1 = entry1.get('value', 0)
                    value2 = entry2.get('value', 0)
                    combined_value = value1 + value2

                    # Formater la date en JJ/MM/AAAA
                    date_str = datetime.strptime(date1, "%Y-%m-%d").strftime("%d/%m/%Y")

                    # Calculer l'index de l'intervalle de 30 minutes
                    hour, minute = map(int, time1[:5].split(":"))
                    half_hour_index = hour * 2 + (minute // 30)

                    # Initialiser la liste de 48 intervalles de 30 minutes
                    if date_str not in measurements_by_date:
                        measurements_by_date[date_str] = [None] * 48

                    # Enregistrer la somme au bon intervalle
                    measurements_by_date[date_str][half_hour_index] = combined_value

        # Insérer les données dans le fichier Excel
        for date, values in measurements_by_date.items():
            if date not in existing_dates:
                # Ajouter une ligne avec les données
                sheet.append([date, "Définitives"] + values)

        # Remplir les cellules vides avec 0
        for row in sheet.iter_rows(min_row=2, values_only=False):
            for cell in row:
                if cell.value is None:  # Vérifier si la cellule est vide
                    cell.value = 0

        # Sauvegarder les modifications dans le fichier Excel
        workbook.save(file_path)
        print(f"Les données ont été mises à jour avec succès dans le fichier : {file_path}")

    else:
        print(f"Erreur lors de la requête API : {response.status_code} - {response.text}")
