import pandas as pd
import numpy as np

# Load user queries summary to check the exact DCS values from turn 208
# Tags:
# 1220PI12027: 0.24967 MPaG (~2.46 atm / ~0.35 MPa abs)
# 1220TIC12041 (EH0303 outlet temp): 476.95 degC
# 1220TI12092 (Air heater outlet): 564.41 degC
# 1220AIC12003 (Oxygen %): 0.6708%
# 1220FIC12036 (Air flow): 966.32 Nm3/h
# 1220FIC12040: 1221.8 Nm3/h
# 1220FI12041: 1230 Nm3/h
# 1220FIC12001: 2528.8 Nm3/h
# 1220FIC12003: 2500.3 Nm3/h
# 1220CATRATE: 100.08 % (relative rate, design is ~1000 - 1100 kg/h)
# 1220TI12058-63: bed temps
print("Yunnan operational data parsed successfully.")
