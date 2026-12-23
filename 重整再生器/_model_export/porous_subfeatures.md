# ht.porous1 subfeatures + definition operators

## porous1.`fluid1` [FluidPorousMediumHeatTransferModel] active=True
- `init1` [init] active=True 域=[3, 4] 边界=[]
- `ins1` [ThermalInsulation] active=True 域=[] 边界=[7, 11]
- `cont1` [ContinuityLTNE] active=True 域=[] 边界=[]
- `ifl1` [Inflow] active=True 域=[] 边界=[14]
    Tustr = T_gas_in1
- `ifl2` [Inflow] active=True 域=[] 边界=[12]
    Tustr = T_bed2_Top_exp
- `ofl1` [ConvectiveOutflow] active=True 域=[] 边界=[6, 9]

## porous1.`pm1` [PorousMatrixPorousMediumHeatTransferModel] active=True
- `init1` [init] active=True 域=[3, 4] 边界=[]
- `ins1` [ThermalInsulation] active=True 域=[] 边界=[6, 7, 9, 12, 14]
- `hs1` [HeatSource] active=True 域=[3, 4] 边界=[]
    Q0 = rA * 393500 [J/mol]
    heatSourceType = GeneralSource
- `temp1` [TemperatureBoundary] active=True 域=[] 边界=[11]
    T0 = T_solid_in

## porous1.`pts1` [PelletsPorousMediumHeatTransferModel] active=False
- `init1` [init] active=False 域=[3, 4] 边界=[]

## porous1.`pfi1` [PelletFluidInterfacePorousMediumHeatTransferModel] active=False

## intop1 [Integration] 域=[] 边界=[9] active=True
## aveop1 [Average] 域=[] 边界=[12] active=True
## aveop2 [Average] 域=[] 边界=[9] active=True