import matplotlib.pyplot as plt
import numpy as np

def plot_power_limits(total_consumption_inst, total_consumption_inst_ec, total_consumption_inst_ext, network_power_limit, consumption_limit_ec, consumption_reduction_ec_abs):
    plt.figure()
    plt.plot(np.linspace(0, 23.5, 48), total_consumption_inst, label='Total Network')
    plt.plot(np.linspace(0, 23.5, 48), total_consumption_inst_ec, label='Energy Community with DR')
    plt.plot(np.linspace(0, 23.5, 48), total_consumption_inst_ext, label='Ext Neighbourhood No DR')
    plt.plot(np.linspace(0, 23.5, 48), [network_power_limit] * 48, label='Network Limit')
    plt.plot(np.linspace(0, 23.5, 48), consumption_limit_ec, label='EC consumption limit')
    plt.plot(np.linspace(0, 23.5, 48), consumption_reduction_ec_abs, label='Reduction Required')
    plt.xlabel('Time (h)')
    plt.ylabel('Power Draw (kW)')
    plt.savefig("static/fig_dso_power_limits.jpg", format="jpg", dpi=300)

def plot_ec_power(total_consumption_inst_ec):
    plt.figure()
    plt.plot(np.linspace(0, 23.5, 48), total_consumption_inst_ec, color='blue', label='Energy Community with DR')
    plt.xlabel('Time (h)')
    plt.ylabel('Power Draw (kW)')
    plt.savefig("static/fig_ec_power.jpg", format="jpg", dpi=300)

def plot_ext_power(total_consumption_inst_ext):
    plt.figure()
    plt.plot(np.linspace(0, 23.5, 48), total_consumption_inst_ext, color='red', label='External network')
    plt.xlabel('Time (h)')
    plt.ylabel('Power Draw (kW)')
    plt.savefig("static/fig_ext_power.jpg", format="jpg", dpi=300)

def plot_consumption_reduction(consumption_reduction_ec_abs):
    plt.figure()
    plt.plot(np.linspace(0, 23.5, 48), consumption_reduction_ec_abs, color='green', label='External network')
    plt.xlabel('Time (h)')
    plt.ylabel('Power Consumption Reduction EC (kW)')
    plt.savefig("static/fig_consumption_reduction.jpg", format="jpg", dpi=300)

def plot_histogram(numeric_data,KernelDensity,bandwidth,interval_columns):
    
    # Plot histogram vs. PDF for a specified time slot (e.g., 00:30)
    specified_slot = 39  # Index of the specified time slot
    specified_data = numeric_data[:, specified_slot].reshape(-1, 1)
    kde_specified = KernelDensity(kernel='gaussian', bandwidth=bandwidth).fit(specified_data)
    specified_x_values = np.linspace(specified_data.min(), specified_data.max(), 500).reshape(-1, 1)
    specified_pdf_values = np.exp(kde_specified.score_samples(specified_x_values))
    plt.figure(figsize=(10, 6))
    plt.hist(specified_data, bins=30, density=True, alpha=0.6, label=f'Histogram of {interval_columns[specified_slot]}')
    plt.plot(specified_x_values, specified_pdf_values, label=f'KDE PDF ({interval_columns[specified_slot]})', linewidth=2)
    plt.xlabel(f'Power Consumption ({interval_columns[specified_slot]})')
    plt.ylabel('Density')
    plt.title(f'Histogram and PDF for Specified Time Slot ({interval_columns[specified_slot]})')
    plt.legend()
    plt.grid(True)
    plt.show()

def plot_sampled_data(interval_columns,consumption_data,sampling_limits,power_reduction):
    
    # Plot sampled data, network limits, and reductions
    plt.figure(figsize=(12, 6))
    plt.plot(interval_columns, consumption_data, label='Sampled Consumption Data', marker='o')
    plt.plot(interval_columns, sampling_limits, label='Network Limits', linestyle='--', linewidth=2.5)
    plt.bar(interval_columns, power_reduction, label='Power Reduction Needed', alpha=0.5, color = 'red')
    plt.xticks(rotation=45)
    plt.xlabel('Time Slots')
    plt.ylabel('Power (kW)')
    plt.title('Sampled Data, Network Limits, and Power Reduction')
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.show()