# Physics features — active flags & key strings

## dl
- `porous1` 多孔介质 1 — active=True
- `axi1` 轴对称 1 — active=True
- `nf1` 无流动 1 — active=True
- `gr1` 重力 1 — active=False
- `init1` 初始值 1 — active=True
- `dcont1` 连续性 1 — active=False
- `out1` 出口 1 — active=True
- `inl2` 入口 2 — active=True
- `out2` 出口 2 — active=True
- `inl1` 入口 1 — active=True

## tds
- `cdm1` 传递属性 1 — active=True
- `axi1` 轴对称 1 — active=True
- `nflx1` 无通量 1 — active=True
- `init1` 初始值 1 — active=True
- `dcont1` 连续性 1 — active=False
- `in1` 流入 1 — active=True | c0=['c_O2_0'] | type=ConcentrationConstraint
- `in2` 流入 2 — active=True | c0=['aveop2(c_O2)+0.21*Q_makeup_std/Q_gas_std*P_abs/R_const/aveop2(T)'] | type=ConcentrationConstraint
- `out1` 流出 1 — active=True
- `reac1` 反应 1 — active=True
- `pc1` 周期性条件 1 — active=False

## tds2
- `cdm1` 传递属性 1 — active=True
- `axi1` 轴对称 1 — active=True
- `nflx1` 无通量 1 — active=True
- `init1` 初始值 1 — active=True
- `dcont1` 连续性 1 — active=False
- `in1` 流入 1 — active=True
- `out1` 流出 1 — active=True
- `reac1` 反应 1 — active=True
- `pc1` 周期性条件 1 — active=True

## ht
- `porous1` 多孔介质 1 — active=True
- `init1` 初始值 1 — active=True
- `axi1` 轴对称 1 — active=True
- `ins1` 热绝缘 1 — active=True
- `idi1` 等温域界面 1 — active=False
- `ltneb1` 局部热非平衡边界 1 — active=True
- `os1` 不透明表面 1 — active=False
- `dcont1` 连续性 1 — active=False
- `hs1` 热源 1 — active=True
- `ifl1` 流入 1 — active=True
- `ifl2` 流入 2 — active=True | Tustr=T0
- `ofl1` 流出 1 — active=True
- `temp1` 温度 1 — active=True
- `pc1` 周期性条件 1 — active=True
- `pc2` 周期性条件 2 — active=False
