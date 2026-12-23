# Regenerator14.mph — Model tree summary

_exported 2026-09-09 02:10:12, COMSOL 6.0_

## Geometry `geom1` (几何 1) — features (6)

- `r1` **矩形 1** [Rectangle] — props: contributeto, selresult, selresultshow, color, customcolor, geomattr, geomattrlevel, posconstr, pos, x, y, rotconstr, rot, type, base, layerold, layername, layer, layerleft, layerright, layerbottom, layertop, lx, ly, sizeconstr …
- `r2` **矩形 2** [Rectangle] — props: contributeto, selresult, selresultshow, color, customcolor, geomattr, geomattrlevel, posconstr, pos, x, y, rotconstr, rot, type, base, layerold, layername, layer, layerleft, layerright, layerbottom, layertop, lx, ly, sizeconstr …
- `r3` **矩形 3** [Rectangle] — props: contributeto, selresult, selresultshow, color, customcolor, geomattr, geomattrlevel, posconstr, pos, x, y, rotconstr, rot, type, base, layerold, layername, layer, layerleft, layerright, layerbottom, layertop, lx, ly, sizeconstr …
- `ls1` **线段 1** [LineSegment] — props: contributeto, selresult, selresultshow, cumselkey, geomattr, geomattrlevel, specify1, vertex1, coord1constr, coord1, specify2, vertex2, coord2constr, coord2
- `ls2` **线段 2** [LineSegment] — props: contributeto, selresult, selresultshow, cumselkey, geomattr, geomattrlevel, specify1, vertex1, coord1constr, coord1, specify2, vertex2, coord2constr, coord2
- `fin` **形成联合体** [Finalize] — props: action, designbool, imprint, createpairs, splitpairs, pairtype, repairtoltype, repairtol, absrepairtol, geomrep

## Materials (2)

- `mat1` **Nitrogen [gas]**
- `pmat2` **Porous Material 1**

## Physics `dl` (达西定律) — features (10)

- `porous1` **多孔介质 1** [PorousMedium]
- `axi1` **轴对称 1** [AxialSymmetry]
- `nf1` **无流动 1** [NoFlow]
- `gr1` **重力 1** [Gravity]
- `init1` **初始值 1** [init]
- `dcont1` **连续性 1** [Continuity]
- `out1` **出口 1** [Outlet]
- `inl2` **入口 2** [Inlet]
- `out2` **出口 2** [Outlet]
- `inl1` **入口 1** [Inlet]

## Physics `tds` (气相传递) — features (10)

- `cdm1` **传递属性 1** [ConvectionDiffusionMigration]
- `axi1` **轴对称 1** [AxialSymmetry]
- `nflx1` **无通量 1** [NoFlux]
- `init1` **初始值 1** [init]
- `dcont1` **连续性 1** [Continuity]
- `in1` **流入 1** [Inflow]
- `in2` **流入 2** [Inflow]
- `out1` **流出 1** [Outflow]
- `reac1` **反应 1** [Reactions]
- `pc1` **周期性条件 1** [PeriodicCondition]

## Physics `tds2` (固相传递) — features (9)

- `cdm1` **传递属性 1** [ConvectionDiffusionMigration]
- `axi1` **轴对称 1** [AxialSymmetry]
- `nflx1` **无通量 1** [NoFlux]
- `init1` **初始值 1** [init]
- `dcont1` **连续性 1** [Continuity]
- `in1` **流入 1** [Inflow]
- `out1` **流出 1** [Outflow]
- `reac1` **反应 1** [Reactions]
- `pc1` **周期性条件 1** [PeriodicCondition]

## Physics `ht` (多孔介质传热) — features (15)

- `porous1` **多孔介质 1** [PorousMediumHeatTransferModel]
- `init1` **初始值 1** [init]
- `axi1` **轴对称 1** [AxialSymmetry]
- `ins1` **热绝缘 1** [ThermalInsulation]
- `idi1` **等温域界面 1** [IsothermalDomainInterface]
- `ltneb1` **局部热非平衡边界 1** [LocalThermalNonequilibriumBoundary]
- `os1` **不透明表面 1** [OpaqueSurface]
- `dcont1` **连续性 1** [Continuity]
- `hs1` **热源 1** [HeatSource]
- `ifl1` **流入 1** [Inflow]
- `ifl2` **流入 2** [Inflow]
- `ofl1` **流出 1** [ConvectiveOutflow]
- `temp1` **温度 1** [TemperatureBoundary]
- `pc1` **周期性条件 1** [PeriodicHeat]
- `pc2` **周期性条件 2** [PeriodicHeat]

## Multiphysics (0)


## Mesh `mesh1` (网格 1) — features (7)

- `size` **大小** [MeshSizeDefault]
- `edg1` **边 1** [Edge]
- `copy1` **复制 1** [Copy]
- `map1` **映射 1** [Map]
- `ftri3` **自由三角形网格 3** [FreeTri]
- `size1` **大小 1** [Size]
- `ftri2` **自由三角形网格 2** [FreeTri]

## Selections (definitions) (0)


## Variable groups (definitions) (1)

- `var1` **变量 1** []

## Probes (definitions) (0)


## Nonlocal couplings / operators (definitions) (60)

- `intop1` **积分 1** [Integration]
- `aveop1` **平均值 1** [Average]
- `aveop2` **平均值 2** [Average]
- `bndsim1` **边界相似性 1** [BoundarySimilarity]
- `bndsim2` **边界相似性 2** [BoundarySimilarity]
- `builder_integrate1` **积分** [Integration]
- `builder_integrate2` **积分** [Integration]
- `builder_average1` **平均值** [Average]
- `builder_integrate3` **积分** [Integration]
- `builder_integrate4` **积分** [Integration]
- `builder_average2` **平均值** [Average]
- `builder_integrate5` **对特征选择积分** [Integration]
- `builder_integrate6` **对特征选择积分** [Integration]
- `builder_integrate7` **对特征选择积分** [Integration]
- `builder_integrate8` **对特征选择积分** [Integration]
- `builder_integrate9` **对特征选择积分** [Integration]
- `src_avg_pc11` **Derived Average 11** [Average]
- `dst_avg_pc11` **Derived Average 11** [Average]
- `src2dst_pc11` **Derived Boundary_similarity 11** [BoundarySimilarity]
- `dst2src_pc11` **Derived Boundary_similarity 11** [BoundarySimilarity]
- `builder_integrate10` **积分** [Integration]
- `builder_integrate11` **积分** [Integration]
- `builder_integrate12` **积分** [Integration]
- `builder_integrate13` **积分** [Integration]
- `builder_integrate14` **积分** [Integration]
- `builder_integrate15` **积分** [Integration]
- `builder_integrate16` **积分** [Integration]
- `builder_integrate17` **积分** [Integration]
- `builder_integrate18` **积分** [Integration]
- `builder_integrate19` **积分** [Integration]
- `builder_integrate20` **积分** [Integration]
- `builder_integrate21` **积分** [Integration]
- `builder_integrate22` **积分** [Integration]
- `builder_integrate23` **积分** [Integration]
- `builder_integrate24` **积分** [Integration]
- `builder_integrate25` **积分** [Integration]
- `builder_integrate26` **积分** [Integration]
- `builder_integrate27` **积分** [Integration]
- `builder_integrate28` **积分** [Integration]
- `builder_integrate29` **积分** [Integration]
- `builder_integrate30` **积分** [Integration]
- `builder_integrate31` **积分** [Integration]
- `builder_integrate32` **积分** [Integration]
- `builder_integrate33` **积分** [Integration]
- `builder_integrate34` **积分** [Integration]
- `builder_integrate35` **积分** [Integration]
- `builder_integrate36` **积分** [Integration]
- `builder_integrate37` **积分** [Integration]
- `builder_integrate38` **积分** [Integration]
- `builder_integrate39` **积分** [Integration]
- `builder_integrate40` **积分** [Integration]
- `builder_integrate41` **积分** [Integration]
- `builder_integrate42` **积分** [Integration]
- `builder_integrate43` **积分** [Integration]
- `builder_integrate44` **积分** [Integration]
- `builder_integrate45` **积分** [Integration]
- `src_avg_pc12` **Derived Average 12** [Average]
- `dst_avg_pc12` **Derived Average 12** [Average]
- `src2dst_pc12` **Derived Boundary_similarity 12** [BoundarySimilarity]
- `dst2src_pc12` **Derived Boundary_similarity 12** [BoundarySimilarity]

## Geometry `pmat2_pellet1_xdim` (几何 (来自“颗粒 1”的额外维度) 1) — features (2)

- `i1` **线段间隔 1** [Interval] — props: contributeto, selresult, selresultshow, geomattr, geomattrlevel, specify, coordsource, coordexcelfilename, coordexcelsheet, coordexcelrange, coordexcelincludeheaders, coordexcelseparateunits, coordexceloverwrite, coordexcelcalculatedvalues, coord, coordvec, coordvec_vector_method, coordvec_vector_start, coordvec_vector_stop, coordvec_vector_step, coordvec_vector_numvalues, coordvec_vector_function, coordvec_vector_interval, coordvec_vector_freqperdec, left …
- `fin` **形成联合体** [Finalize] — props: action, designbool, imprint, createpairs, splitpairs, pairtype, repairtoltype, repairtol, absrepairtol, geomrep

## Materials (0)


## Multiphysics (0)


## Mesh `pmat2_pellet1_xdim` (Mesh) — features (2)

- `size` **大小** [MeshSizeDefault]
- `ls_edg_1` **边 1** [Edge]

## Selections (definitions) (0)


## Variable groups (definitions) (0)


## Probes (definitions) (0)


## Nonlocal couplings / operators (definitions) (0)


## Geometry `pmat2_fluid1_xdim` (几何 (来自“流体 1”的额外维度) 1) — features (2)

- `i1` **点 1** [Point] — props: contributeto, selresult, selresultshow, geomattr, geomattrlevel, p, pid, pvalid
- `fin` **形成联合体** [Finalize] — props: action, designbool, imprint, createpairs, splitpairs, pairtype, repairtoltype, repairtol, absrepairtol, geomrep

## Materials (0)


## Multiphysics (0)


## Mesh `pmat2_fluid1_xdim` (Mesh) — features (2)

- `size` **大小** [MeshSizeDefault]
- `pnt1` **点 1** [Point]

## Selections (definitions) (0)


## Variable groups (definitions) (0)


## Probes (definitions) (0)


## Nonlocal couplings / operators (definitions) (0)


## Functions (model level) (3)

- `builder_an3` **解析** [Analytic]
- `builder_an1` **解析** [Analytic]
- `builder_an4` **黑体辐射强度** [Analytic]

## Study `std1` (研究 1) — steps (1)

- `stat` **稳态** [Stationary]

## Solutions (1)

- `sol1`

## Results — top level (16)

- `pg1` **压力 (dl)** [PlotGroup2D]
- `pg2` **压力，三维 (dl)** [PlotGroup3D]
- `pg3` **速度，三维 (dl) 1** [PlotGroup3D]
- `pg4` **浓度，三维 (O2)** [PlotGroup3D]
- `pg5` **浓度，三维 (C) 1** [PlotGroup3D]
- `pg8` **温度，平均 (T) ** [PlotGroup3D]
- `pg10` **温度，温差 (T) 1.1.1** [PlotGroup3D]
- `pg11` **温度，气相 (T) 1.1.1.1** [PlotGroup3D]
- `pg12` **温度，气相 (T) 1.1.1.1.1** [PlotGroup3D]
- `pg13` **温度 (Tg)  1** [PlotGroup2D]
- `pg16` **温度 (Ts)  1.1** [PlotGroup2D]
- `pg14` **浓度 (C)  1.1** [PlotGroup2D]
- `pg15` **浓度 (O2)  1.1.1** [PlotGroup2D]
- `pg6` **一维绘图组 6** [PlotGroup1D]
- `pg7` **一维绘图组 7** [PlotGroup1D]
- `pg9` **一维绘图组 9** [PlotGroup1D]

## Results — derived values (numerical) (19)

- `av1` **线平均值 1** [AvLine]
- `av2` **线平均值 2** [AvLine]
- `av3` **线平均值 3** [AvLine]
- `av4` **线平均值 4** [AvLine]
- `int1` **体积分 1** [IntVolume]
- `int2` **表面积分 2** [IntSurface]
- `av5` **表面平均值 5** [AvSurface]
- `int3` **线积分 3** [IntLine]
- `av6` **线平均值 6** [AvLine]
- `av7` **线平均值 7** [AvLine]
- `max1` **表面最大值 1** [MaxSurface]
- `max2` **表面最大值 2** [MaxSurface]
- `pev1` **点计算 1** [EvalPoint]
- `av8` **线平均值 8** [AvLine]
- `av9` **线平均值 9** [AvLine]
- `av10` **线平均值 10** [AvLine]
- `av11` **线平均值 11** [AvLine]
- `max3` **表面最大值 3** [MaxSurface]
- `max4` **表面最大值 4** [MaxSurface]

## Results — datasets (8)

- `dset1` **研究 1/解 1** [Solution]
- `rev1` **二维旋转** [Revolve2D]
- `cln1` **二维截线 1** [CutLine2D]
- `cln2` **二维截线 2** [CutLine2D]
- `cln3` **二维截线 3** [CutLine2D]
- `cln4` **二维截线 4** [CutLine2D]
- `cln5` **二维截线 5** [CutLine2D]
- `cpt1` **二维截点 1** [CutPoint2D]

## Results — exports (0)


## Plot group `pg1` (压力 (dl)) (2)

- `surf1` **表面** [Surface]
- `str1` **流线 1** [Streamline]

## Plot group `pg2` (压力，三维 (dl)) (1)

- `surf1` **表面** [Surface]

## Plot group `pg3` (速度，三维 (dl) 1) (2)

- `surf1` **表面** [Surface]
- `arws1` **面上箭头 1** [ArrowSurface]

## Plot group `pg4` (浓度，三维 (O2)) (1)

- `surf1` **表面** [Surface]

## Plot group `pg5` (浓度，三维 (C) 1) (1)

- `surf1` **表面** [Surface]

## Plot group `pg8` (温度，平均 (T) ) (1)

- `surf1` **表面** [Surface]

## Plot group `pg10` (温度，温差 (T) 1.1.1) (1)

- `surf1` **表面** [Surface]

## Plot group `pg11` (温度，气相 (T) 1.1.1.1) (1)

- `surf1` **表面** [Surface]

## Plot group `pg12` (温度，气相 (T) 1.1.1.1.1) (1)

- `surf1` **表面** [Surface]

## Plot group `pg13` (温度 (Tg)  1) (2)

- `surf1` **表面** [Surface]
- `con1` **等值线 1** [Contour]

## Plot group `pg16` (温度 (Ts)  1.1) (2)

- `surf1` **表面** [Surface]
- `con1` **等值线 1** [Contour]

## Plot group `pg14` (浓度 (C)  1.1) (2)

- `surf1` **表面** [Surface]
- `con1` **等值线 1** [Contour]

## Plot group `pg15` (浓度 (O2)  1.1.1) (2)

- `surf1` **表面** [Surface]
- `con1` **等值线 1** [Contour]

## Plot group `pg6` (一维绘图组 6) (5)

- `lngr1` **线结果图 1** [LineGraph]
- `lngr2` **线结果图 2** [LineGraph]
- `lngr3` **线结果图 3** [LineGraph]
- `lngr4` **线结果图 4** [LineGraph]
- `lngr5` **线结果图 5** [LineGraph]

## Plot group `pg7` (一维绘图组 7) (5)

- `lngr1` **线结果图 1** [LineGraph]
- `lngr2` **线结果图 2** [LineGraph]
- `lngr3` **线结果图 3** [LineGraph]
- `lngr4` **线结果图 4** [LineGraph]
- `lngr5` **线结果图 5** [LineGraph]

## Plot group `pg9` (一维绘图组 9) (5)

- `lngr1` **线结果图 1** [LineGraph]
- `lngr2` **线结果图 2** [LineGraph]
- `lngr3` **线结果图 3** [LineGraph]
- `lngr4` **线结果图 4** [LineGraph]
- `lngr5` **线结果图 5** [LineGraph]
