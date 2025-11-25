import pandas as pd
import numpy as np
from sklearn.neighbors import KernelDensity
from openpyxl import Workbook
from datetime import datetime as dt, timedelta
import random
from sklearn.model_selection import GridSearchCV

def log_likelihood_scorer(estimator, X, y=None):
    return estimator.score(X)

def silverman_h(x):
    x = np.asarray(x)
    n = len(x)
    sigma = np.std(x, ddof=1)
    q75, q25 = np.percentile(x, [75, 25])
    iqr = q75 - q25
    sigma_eff = min(sigma, iqr / 1.34) if (iqr > 0) else sigma
    return 1.06 * sigma_eff * n ** (-1/5)

def bandwidth_hybrid(slot_data, cv=5):
    """
    1. Compute Silverman's rule-of-thumb h0
    2. Define a small grid around h0, e.g. [h0/2 … 2*h0]
    3. Do 5-fold CV over that grid
    """
    x = slot_data.reshape(-1,1)
    h0 = silverman_h(slot_data)
    # small grid: half to double of h0
    h_grid = np.linspace(h0/2, 2*h0, 10)
    grid = GridSearchCV(
        KernelDensity(kernel="gaussian"),
        {"bandwidth": h_grid},
        cv=cv,
        scoring=log_likelihood_scorer,
        n_jobs=-1
    )
    grid.fit(x)
    return grid.best_params_["bandwidth"]

async def generate_congestion_scenario_turkish(dso_data, rte_data):
    # Extract numeric columns (30-minute intervals)
    interval_columns = rte_data.columns[2:]  # Exclude 'Date' and 'Type de données'
    numeric_data = rte_data[interval_columns].to_numpy(dtype=float)

    #Normalise and Scale the numeric data for Turkish pilot
    total = numeric_data.sum()
    num_rows = len(numeric_data)
    annual_consumption_turkish_pilot = 26435 # in KWh
    scaling_turkish_pilot = annual_consumption_turkish_pilot * (num_rows / 365)
    if total != 0:
        numeric_data = numeric_data / total # normalised so that sum is 1
        numeric_data = numeric_data * scaling_turkish_pilot
    else:
        # optional: handle the “all-zero” edge case
        pass
    # Now numeric_data.sum() == 1.0

    # Initialize variables
    no_of_samples = 5
    bandwidth = 0.1
    consumption_data = []
    sampling_limits = []
    power_reduction = []

    # Loop through each time slot to fit KDE, sample, and compute reductions
    for i, time_slot in enumerate(interval_columns):
        # Extract data for the current time slot
        slot_data = numeric_data[:, i].reshape(-1, 1)

        # Fit KDE
        h_best   = bandwidth_hybrid(slot_data)
        kde = KernelDensity(kernel='gaussian', bandwidth=h_best).fit(slot_data)

        # Generate range for plotting PDF
        x_values = np.linspace(slot_data.min(), slot_data.max(), 500).reshape(-1, 1)

        # Evaluate PDF
        pdf_values = np.exp(kde.score_samples(x_values))

        # Sample from the PDF
        samples = kde.sample(no_of_samples).flatten()
        avg_sample = np.mean(samples)
        consumption_data.append(avg_sample*2) # multiplication with 2 to convert from KWh to KW under 30 minutes sampling
        
    # Compute synthetic limit
    max_sample = max(consumption_data)
    limit = 0.85 * max_sample * (1 + np.random.uniform(-0.05,0.05))

    for i, time_slot in enumerate(interval_columns):

        sampling_limits.append(limit)

        # Calculate power reduction needed, min threshold exceed 0.02 for power to be reduced
        reduction = max(0, consumption_data[i] - sampling_limits[i]) if max(0, consumption_data[i] - sampling_limits[i])>0.2 else 0
        power_reduction.append(reduction)

    # Identify continuous series of positive reductions
    series_info = []
    current_start = None
    current_length = 0

    for i, value in enumerate(power_reduction):
        if value > 0:
            if current_start is None:
                current_start = i
            current_length += 1
        else:
            if current_start is not None:
                series_info.append((current_start, current_length))
                current_start = None
                current_length = 0

    # Handle the case where a series ends at the last element
    if current_start is not None:
        series_info.append((current_start, current_length))

    # Generate a single XML message with multiple <ISP> entries
    timestamp = dt.utcnow().isoformat() + "Z"
    expiration_datetime = (dt.utcnow() + timedelta(days=1)).isoformat() + "Z"
    message_id = random.randint(100, 999)
    conversation_id = random.randint(10, 99)
    congestion_point = random.randint(100, 9999)

    xml_string = (
        f'<FlexRequest>\n'
        f'  <SenderDomain>dso</SenderDomain>\n'
        f'  <RecipientDomain>urn:ngsi-ld:EnergyCommunity:UEDAS-TR</RecipientDomain>\n'
        f'  <TimeStamp>{timestamp}</TimeStamp>\n'
        f'  <MessageID>{message_id}</MessageID>\n'
        f'  <ConversationID>{conversation_id}</ConversationID>\n'
        f'  <Revision>0</Revision>\n'
        f'  <ISP-Duration>PT15M</ISP-Duration>\n'
        f'  <Period>\n'
        f'    <start>{dt.utcnow().isoformat() + "Z"}</start>\n'
        f'    <end>{(dt.utcnow() + timedelta(days=1)).isoformat() + "Z"}</end>\n'
        f'  </Period>\n'
        f'  <CongestionPoint>{congestion_point}</CongestionPoint>\n'
        f'  <ExpirationDateTime>{expiration_datetime}</ExpirationDateTime>\n'
        )

    for start, length in series_info:
        reduction_start = ((2 * (1 + start))//4 ) *4 # Start position in minutes
        reduction_duration = max(((2 * length)//4) * 4, 4)  # Duration in minutes

        xml_string += (
            f'  <ISP>\n'
            f'    <Disposition>requested</Disposition>\n'
            f'    <MinPower>{0.3 * max(power_reduction[start:start + length]) * 1000}</MinPower>\n'
            f'    <MaxPower>{max(power_reduction[start:start + length]) * 1000}</MaxPower>\n'
            f'    <Start>{reduction_start}</Start>\n'
            f'    <Duration>{reduction_duration}</Duration>\n'
            f'    <Incentive>\n'
            f'      <Type>Percentage</Type>\n'
            f'      <Value>{round((1 - 0.75 * np.random.uniform(0.89, 1.3)) * 0.5 * np.random.uniform(0.75, 1.3) * 100, 2)}</Value>\n'
            f'      <Description>Percentage discount on electricity bill during the next ISP for compliance</Description>\n'
            f'    </Incentive>\n'
            f'    <Penalty>\n'
            f'      <Type>Percentage</Type>\n'
            f'      <Value>{200 if (1 - 0.75 * np.random.uniform(0.89, 1.3)) > 0.20 else 0}</Value>\n'
            f'      <Description>Penalty on the shortfall in supplying minimum flexibility in the current ISP</Description>\n'
            f'    </Penalty>\n'
            f'  </ISP>\n'
        )

    xml_string += '</FlexRequest>'
    
    return xml_string

async def generate_congestion_scenario(dso_data, rte_data,energy_community):
    # Normalize and clean power data
    # Extract numeric columns (30-minute intervals)
    interval_columns = rte_data.columns[2:]  # Exclude 'Date' and 'Type de données'
    numeric_data = rte_data[interval_columns].to_numpy(dtype=float)

    # Initialize variables
    no_of_samples = 5
    bandwidth = 0.005
    consumption_data = []
    sampling_limits = []
    power_reduction = []

    # Loop through each time slot to fit KDE, sample, and compute reductions
    for i, time_slot in enumerate(interval_columns):
        # Extract data for the current time slot
        slot_data = numeric_data[:, i].reshape(-1, 1)

        # Fit KDE
        kde = KernelDensity(kernel='gaussian', bandwidth=bandwidth).fit(slot_data)

        # Generate range for plotting PDF
        x_values = np.linspace(slot_data.min(), slot_data.max(), 500).reshape(-1, 1)

        # Evaluate PDF
        pdf_values = np.exp(kde.score_samples(x_values))

        # Sample from the PDF
        samples = kde.sample(no_of_samples).flatten()
        avg_sample = np.mean(samples)
        consumption_data.append(avg_sample*2) # multiplication with 2 to convert from KWh to KW under 30 minutes sampling
        
    # Compute synthetic limit
    max_sample = max(consumption_data)
    limit = 0.85 * max_sample * (1 + np.random.uniform(-0.05,0.05))

    for i, time_slot in enumerate(interval_columns):

        sampling_limits.append(limit)

        # Calculate power reduction needed, min threshold exceed 0.02 for power to be reduced
        reduction = max(0, consumption_data[i] - sampling_limits[i]) if max(0, consumption_data[i] - sampling_limits[i])>0.02 else 0
        power_reduction.append(reduction)

    # Identify continuous series of positive reductions
    series_info = []
    current_start = None
    current_length = 0

    for i, value in enumerate(power_reduction):
        if value > 0:
            if current_start is None:
                current_start = i
            current_length += 1
        else:
            if current_start is not None:
                series_info.append((current_start, current_length))
                current_start = None
                current_length = 0

    # Handle the case where a series ends at the last element
    if current_start is not None:
        series_info.append((current_start, current_length))

    # Generate a single XML message with multiple <ISP> entries
    timestamp = dt.utcnow().isoformat() + "Z"
    expiration_datetime = (dt.utcnow() + timedelta(days=365)).isoformat() + "Z"
    message_id = random.randint(100, 999)
    conversation_id = random.randint(10, 99)
    congestion_point = random.randint(100, 9999)

    xml_string = (
        f'<FlexRequest>\n'
        f'  <SenderDomain>dso</SenderDomain>\n'
        f'  <RecipientDomain>{energy_community}</RecipientDomain>\n'
        f'  <TimeStamp>{timestamp}</TimeStamp>\n'
        f'  <MessageID>{message_id}</MessageID>\n'
        f'  <ConversationID>{conversation_id}</ConversationID>\n'
        f'  <Revision>0</Revision>\n'
        f'  <ISP-Duration>PT15M</ISP-Duration>\n'
        f'  <Period>\n'
        f'    <start>{dt.utcnow().isoformat() + "Z"}</start>\n'
        f'    <end>{(dt.utcnow() + timedelta(days=1)).isoformat() + "Z"}</end>\n'
        f'  </Period>\n'
        f'  <CongestionPoint>{congestion_point}</CongestionPoint>\n'
        f'  <ExpirationDateTime>{expiration_datetime}</ExpirationDateTime>\n'
        )

    for start, length in series_info:
        reduction_start = 2 * (1 + start)  # Start position in minutes
        reduction_duration = 2 * length  # Duration in minutes

        xml_string += (
            f'  <ISP>\n'
            f'    <Disposition>requested</Disposition>\n'
            f'    <MinPower>{max(min(power_reduction[start:start + length]),0.4 * max(power_reduction[start:start + length])) * 1000}</MinPower>\n'
            f'    <MaxPower>{max(power_reduction[start:start + length]) * 1000}</MaxPower>\n'
            f'    <Start>{reduction_start}</Start>\n'
            f'    <Duration>{reduction_duration}</Duration>\n'
            f'    <Incentive>\n'
            f'      <Type>Percentage</Type>\n'
            f'      <Value>{round((1 - 0.75 * np.random.uniform(0.89, 1.3)) * 0.5 * np.random.uniform(0.75, 1.3) * 100, 2)}</Value>\n'
            f'      <Description>Percentage discount on electricity bill during the next ISP for compliance</Description>\n'
            f'    </Incentive>\n'
            f'    <Penalty>\n'
            f'      <Type>Percentage</Type>\n'
            f'      <Value>{200 if (1 - 0.75 * np.random.uniform(0.89, 1.3)) > 0.20 else 0}</Value>\n'
            f'      <Description>Penalty on the shortfall in supplying minimum flexibility in the current ISP</Description>\n'
            f'    </Penalty>\n'
            f'  </ISP>\n'
        )

    xml_string += '</FlexRequest>'
    #plot_histogram(numeric_data,KernelDensity,bandwidth,interval_columns)
    #plot_sampled_data(interval_columns,consumption_data,sampling_limits,power_reduction)
    with open("static/dso_signal.xml", "w") as file:
        file.write(xml_string)

    return xml_string