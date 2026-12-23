import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import matplotlib as mpl

# Set font styling
mpl.rcParams['font.family'] = 'serif'
mpl.rcParams['font.serif'] = ['Times New Roman']
mpl.rcParams['font.size'] = 10
mpl.rcParams['axes.unicode_minus'] = False 

# Read the data
df = pd.read_csv('padsim_dataset_10params_2D_20000.csv')

# Filter successful runs
df_success = df[df['Status'] == 'Success'].copy()

# Identify Y variables (outputs)
y_cols = [col for col in df_success.columns if col.startswith('Y_') or col.startswith('Decoke_')]

# Convert to numeric just in case
for col in y_cols:
    df_success[col] = pd.to_numeric(df_success[col], errors='coerce')

df_success = df_success.dropna(subset=y_cols)

print(f"Total Success Runs Processed: {len(df_success)}")
print(f"Number of Y variables: {len(y_cols)}")

# Create a figure for histograms
n_cols = 4
n_rows = int(np.ceil(len(y_cols) / n_cols))

fig, axes = plt.subplots(n_rows, n_cols, figsize=(20, 4 * n_rows))
axes = axes.flatten()

for i, col in enumerate(y_cols):
    ax = axes[i]
    # Use seaborn histplot for nice styling with KDE
    sns.histplot(data=df_success, x=col, kde=True, bins=50, color='royalblue', ax=ax, edgecolor='black', linewidth=0.5)
    
    # Calculate some basic stats to display
    mean_val = df_success[col].mean()
    std_val = df_success[col].std()
    
    ax.set_title(f'{col}\nMean: {mean_val:.2f} | Std: {std_val:.2f}', fontweight='bold')
    ax.set_xlabel('')
    ax.set_ylabel('Frequency')
    ax.grid(True, linestyle='--', alpha=0.5)

# Hide any unused subplots
for j in range(i + 1, len(axes)):
    fig.delaxes(axes[j])

plt.tight_layout()
plt.savefig('y_variables_histograms.png', dpi=300)
print("Saved histograms to y_variables_histograms.png")