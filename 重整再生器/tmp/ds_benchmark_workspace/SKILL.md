---
name: comsol-livelink
description: >-
  Use this skill whenever working with COMSOL, MATLAB LiveLink, or regenerating reactor models. Single source of truth containing the user-friendly factory data sheet, polymorphic semantic & 3-level DAG node matrix, multi-strategy remodeling decision tree, 4-stage gate pipeline, headless SOP, and zero-detour rules.
---
# AI 驱动 MATLAB LiveLink 控制 COMSOL 反应器建模、重构与数据提取全栈指南 (Single Source of Truth)

> **核心定位**：本文档是 Agent 接管 COMSOL 多物理场仿真任务的**唯一核心知识底座**。它同时解决三大核心问题：
> 1. **对人类使用者友好（零建模门槛）**：提供类似设计院对接工厂的“标准化装置数据采集表”，人类只需按表提供设备尺寸与 DCS 工艺表，无需了解 COMSOL 内部节点，由 Agent 自动完成物理量换算与拓扑映射；
> 2. **对 AI 零歧义可读（承载人类工程经验的 DAG 契约）**：将人类专家的隐性建模经验（如串联折返补氧、变截面固相质量通量守恒、LTNE 双温飞温捕捉）铆定在精确到第 3 层的 Java API 路径与空间坐标锚点上，并提供多构型、多建模策略的切换矩阵；
> 3. **正向四阶段自动化流水线（而非事后错题本）**：确立“3 级全量探查 $\to$ 四层重锚定静态审计 $\to$ 稀疏网格 10 秒级快速试算 $\to$ 清理归档”的标准流水线。

---

## 一、 面向人类使用者的工业装置数据采集单与自动换算引擎 (Factory Data Sheet)

当人类要求建立或修改一个反应器模型但信息不全时，Agent **严禁向人类询问 COMSOL 内部节点名（如 `dl.out2` 怎么设）**，而应按以下**固定四模块表格**引导人类提供“工厂语言”数据（或从人类提供的图纸/文档中按表提取），随后由 Agent 自动换算为 COMSOL 内部参数。

### 1. 模块 A：装置构型与流向拓扑选型表（多选一）

| 构型代号 | 工业装置典型代表 | 几何截面特征 (2D 轴对称 $r$-$z$) | 气固两相流动与耦合拓扑特征 (人类工程图景) |
| :--- | :--- | :--- | :--- |
| **`Type-1`<br>两段串联柱状移动床** | 齐鲁石化再生器<br>(`Regenerator14.mph`) | 上下两个等截面矩形环隙床层 (`Domain 4` 一段 + `Domain 3` 二段) + 中间落料隔离带 (`Domain 2`) | **诡谲气相串联折返**：催化剂自上而下串联穿过一、二段（通过 `bndsim1/2` 和 `pc1` 传递残炭与热量）；烧焦气从一段外壁向内穿入中心管后，经 `aveop1/2` 提取平均温浓并补充新鲜风（`Q_makeup_std`），折返从二段外壁再次向内穿透。 |
| **`Type-2`<br>单段等截面柱状床** | 云南石化再生器<br>(简化圆柱过渡版) | 单个矩形环隙床层 (`Domain 1`，内外半径 $R_{\text{in}}, R_{\text{out}}$ 恒定) | **单段错流直排**：彻底砍掉二段床层、段间折返算子与补风回路；催化剂自顶向底等速平推下落（常数速度 `z_velocity`），烧焦气自外壁向内筛网单次穿透后直接放空 (`p0 = 0`)。 |
| **`Type-3`<br>单段变截面圆台床** | 云南石化再生器<br>(真实内锥筛网版) | 单个直角梯形 `Polygon` (`pol1`，外筛网直筒 $R_{\text{out}}$，内筛网上宽 $R_{\text{in,top}}$ 下窄 $R_{\text{in,bot}}$) | **变截面质量守恒错流**：由于内筛网呈上宽下窄的圆台斜面，环隙截面积随高度 $z$ 变化；**固相下落速度严禁设为常数**，必须构建随高度 $z$ 连续变化的解析速度场 $u_z(z)$ 以保证各横截面催化剂质量通量严格守恒。 |
| **`Type-4`<br>其他新装置构型** | 轴向固定床 / 径向反应器等 | 任意新几何多边形或组合体 | 若与母本拓扑差异过大，Agent 自动切换至**策略 III（基于坐标框选的从零建构法）**，仅复用母本动力学与物性。 |

### 2. 模块 B：设备几何尺寸与工厂 DCS 工艺边界采集表（附齐鲁/云南基准对照）

人类只需填写第 3 列（工厂单位），Agent 自动按第 5 列公式生成 COMSOL 表达式：

| 参数类别 | 采集项名称 (工厂语言) | 建议符号 | 齐鲁两段母本值 (`Type-1`) | 云南单段圆台值 (`Type-3`) | Agent 自动转译规则与工程说明 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **几何尺寸** | 单段床层有效高度 | `H_bed` (`H1`) | `4.00 [m]` | `4.84 [m]` | 对应轴向坐标范围 $z \in [0, H_{\text{bed}}]$ |
| **几何尺寸** | 外筛网(催化剂外缘)半径 | `R_out` (`Ra2`) | `0.925 [m]` | `1.25 [m]` | 气相进气外圆柱面半径 |
| **几何尺寸** | 顶部内筛网(中心管)半径 | `R_in_top` (`R_in`) | `0.625 [m]` | `1.00 [m]` | 若为等截面柱床，则 `R_in_top = R_in_bot = R_in` |
| **几何尺寸** | 底部内筛网(中心管)半径 | `R_in_bot` | `0.625 [m]` | `0.75 [m]` | 圆台构型下窄上宽：$R_{\text{in}}(z) = R_{\text{in,bot}} + (R_{\text{in,top}}-R_{\text{in,bot}})\frac{z}{H_{\text{bed}}}$ |
| **固相进料** | 催化剂循环质量流量 | `M_cat` | `500 [kg/h]` | `1100 [kg/h]` | COMSOL 自动识别 `[kg/h]` 转为国际单位 `[kg/s]` |
| **固相进料** | 待生催化剂入口温度 | `T_solid_in` | `462.6 [degC]` | `440 [degC]` | 绑定至顶面固相进料边界 (`713.15 K`) |
| **固相进料** | 待生催化剂初始积碳率 | `w_coke_in` | `0.0085` (0.85%) | `0.038` (3.8%) | 自动换算摩尔浓度：`c_C_0 = rho_b * w_coke_in / 0.012[kg/mol]` |
| **气相进料** | 一段主烧焦风标况流量 | `Q_gas_std` | `4650 [m^3/h]` | `18000 [m^3/h]` | 标况体积流量，用于结合 `P_abs, T_gas_in1` 折算工况进风流速 |
| **气相进料** | 一段主烧焦风入口温度 | `T_gas_in1` | `495.6 [degC]` | `476.9 [degC]` | 绑定至外壁气相进料边界 (`750.05 K`) |
| **气相进料** | 一段进风氧摩尔分数 | `y_O2_in1` | `0.0055` (0.55%) | `0.0067` (0.67%) | 自动换算摩尔浓度：`c_O2_0 = (P_abs/(8.314[J/(mol*K)]*T_gas_in1))*y_O2_in1` |
| **操作压力** | 再生器操作绝对压力 | `P_abs` | `0.34 [MPa]` | `0.35 [MPa]` | **注意**：若工厂提供表压 `MPa(g)`，必须加 `0.10 [MPa]` 转为绝压 |
| **物性/动力学** | 催化剂堆积密度 / 颗粒半径 | `rho_b` / `r_pe` | `560 [kg/m^3]` / `8.5e-4 [m]` | 同左 | 气固体积换热系数 `alpha_h_gs = 3850[W/m^3/K]`，活化能 `E_a = -130000[J/mol]` |

### 3. 模块 C：从工厂参数到 COMSOL 派生变量的标准转换公式组
无论采用何种构型，Agent 在修改几何与进料时，必须同步确保全局参数与 `var1` 中的派生公式自洽：
- **气相入口侧面积**：`A_side = 2 * pi * R_out * H_bed`
- **气相外壁法向进风速度**：`Velocity_Inward = (Q_gas_std * (1[atm]/P_abs) * (T_gas_in1 / 293.15[K])) / A_side`
- **变截面局部内径 (`var1`)**：`R_in_local = R_in_bot + (R_in_top - R_in_bot) * (z / H_bed)`
- **变截面局部环隙面积 (`var1`)**：`A_cross_local = pi * (R_out^2 - R_in_local^2)`
- **质量守恒连续固相下落速度 (`var1`)**：`u_solid_z = -(M_cat) / (rho_b * A_cross_local)`

---

## 二、 多构型可切换的“AI 语义与全量 DAG 节点契约矩阵” (Polymorphic Semantic & DAG Matrix)

### 1. 建模执行策略决策树（Agent 按场景智能切换三种路线）

面对不同改构任务时，Agent 应根据以下准则在三种建模策略中择优执行：

| 策略代号与名称 | 适用场景判据 | 核心执行逻辑 | 优缺点与耗时 |
| :--- | :--- | :--- | :--- |
| **策略 I：单脚本一步直达手术法**<br>*(One-Pass Direct Surgery，**默认首选**)* | 母本结构已由下方契约矩阵建档（如从齐鲁两段改云南单段圆台/圆柱），目标物理场种类不变 | 在单个 `.m` 脚本内依次完成：参数写入 $\to$ 停用跨段算子与复制网格 $\to$ 切除旧几何并建 `Polygon` $\to$ **四层显式重锚定** $\to$ 稀疏网格单次 `runAll`。 | **极速（单次 8~15s）**，无中间冗余 `.mph` 文件，一步到位。 |
| **策略 II：两步渐进解耦法**<br>*(Two-Step Decoupling，**强非线性备选**)* | 面对未知高刚性反应体系，一步同时改几何与大跨度进料容易发散，需隔离“物理发散”与“拓扑断链” | **Step 1**：不动原几何与网格，先注入新装置 6 大进料工况跑通收敛（消除死区奇异）；<br>**Step 2**：按层级停用跨段算子、切除二段几何并重绑四层选择集。 | 排错边界清晰，适合首次探索未知反应动力学参数。 |
| **策略 III：基于坐标框选的从零构建法**<br>*(Bounding-Box Clean-Slate，**跨构型重构**)* | 目标装置几何拓扑与母本截然不同（如三维床层、轴向固定床），修补旧模型残骸代价高于新建 | 仅用探查脚本提取母本的 `param`、`var1`（反应速率 `rA`）与 `material` 属性；新建空白组件，构建新几何后用 `mphselectbox(model,'geom1',box,'boundary')` 按空间坐标自动框选绑定进出口。 | 彻底摆脱旧模型历史包袱与废弃节点残留。 |

### 2. 空间拓扑锚点定义（隔离几何实体 ID 洗牌）

当切除旧矩形（`r1, r2, r3, ls1, ls2`）并新建单段多边形 `pol1`（四角点按逆时针/顺时针定义为底内 `[R_in_bot, 0]`、底外 `[R_out, 0]`、顶外 `[R_out, H_bed]`、顶内 `[R_in_top, H_bed]`）后，COMSOL 会将原 4 个域、14 条边界重排为 **1 个域、4 条边界**（修改后务必用 `mphgetcoords` 复核）：
- **`DOM_BED1` (`Domain 1`)**：单段催化剂环隙/圆台床层域（母本中对应一段 `Domain 4` + 二段 `Domain 3`）。
- **`BND_GAS_OUT1` (`Boundary 1`)**：内筛网中心管集气出流壁（$r: R_{\text{in,bot}} \to R_{\text{in,top}}, z: 0 \to H_{\text{bed}}$，母本对应一段 `Boundary 8`）。
- **`BND_CAT_OUT1` (`Boundary 2`)**：床层底部再生催化剂出料环面（$z = 0, r: R_{\text{in,bot}} \to R_{\text{out}}$，母本对应一段底面 `Boundary 9`）。
- **`BND_CAT_IN1` (`Boundary 3`)**：床层顶部待生催化剂落料环面（$z = H_{\text{bed}}, r: R_{\text{in,top}} \to R_{\text{out}}$，母本对应一段顶面 `Boundary 14`）。
- **`BND_GAS_IN1` (`Boundary 4`)**：外筛网直筒主烧焦风进气壁（$r = R_{\text{out}}, z: 0 \to H_{\text{bed}}$，母本对应一段外壁 `Boundary 13`）。

### 3. 全生命周期 3 级 API 节点语义与多构型切换总表（核心契约表）

> **极其重要**：物理删除旧几何实体后，COMSOL 底层会将所有显式指向旧域 `[3, 4]` 或旧边界的节点重置为空集 `[]`。下表完整列出了全部 **4 大必绑层级（材料层、父物理场与二级反应层、三级 LTNE 传热层、映射网格层）** 及三种构型下的精确操作：

| 所属层级 | 精确 Java API 路径 (Tree Path) | 选择集属性 | 人类物理图景与工程机理语义 (Human Domain Knowledge) | `Type-1` 两段柱床<br>(齐鲁母本状态) | `Type-2` 单段柱床<br>(单段等截面动作) | `Type-3` 单段圆台床<br>(云南变截面动作) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1. 材料层** | `model.material('pmat2')` | Editable (2D) | **催化剂床层多孔介质材料**（提供达西渗透率 `kappa=1.67e-9`、孔隙率 `0.4`、固相导热系数；**漏绑必报 `kappa` 未定义**） | Active: `1`<br>Sel: `[3, 4]` | **REBIND**:<br>`.selection.set([1])` | **REBIND**:<br>`.selection.set([1])` |
| **1. 材料层** | `model.material('mat1')` | Editable (2D) | 氮气/烧焦气流体基准物性（被多孔介质内部引用，自身域选择为空） | Active: `1`<br>Sel: `[]` | 保持 `Sel: []` | 保持 `Sel: []` |
| **2. 耦合算子** | `model.cpl('aveop1')`<br>`model.cpl('aveop2')` | Editable (1D) | **一段内管出口气相均值算子**：提取一段出气平均压力/温度/残氧，供二段折返进风补氧公式调用（**删几何前不关必报源选择为空**） | Active: `1`<br>Sel: `[9]`, `[10]` | **DEACTIVATE**:<br>`.active(false)` | **DEACTIVATE**:<br>`.active(false)` |
| **2. 耦合算子** | `model.cpl('bndsim1')`<br>`model.cpl('bndsim2')` | Editable (1D) | **跨段边界相似映射算子**：将一段底面的固相残炭与压力分布跨越落料管映射至二段顶面 | Active: `1`<br>Sel: `[8]`, `[7]` | **DEACTIVATE**:<br>`.active(false)` | **DEACTIVATE**:<br>`.active(false)` |
| **2. 耦合算子** | `model.cpl('intop1')` | Editable (2D) | 反应区积分算子（辅助后处理统计） | Active: `1`<br>Sel: `[3, 4]` | **DEACTIVATE**:<br>`.active(false)` | **DEACTIVATE**:<br>`.active(false)` |
| **3. 达西流 `dl`** | `model.physics('dl')` | Editable (2D) | **达西定律父物理场**：主导气体在催化剂床层空隙中的径向层流穿透压降（**统领内部锁定的 `dl.porous1`**） | Active: `1`<br>Sel: `[3, 4]` | **REBIND**:<br>`.selection.set([1])` | **REBIND**:<br>`.selection.set([1])` |
| **3. 达西流 `dl`** | `dl.feature('porous1')` | **Locked** | 多孔介质流阻主特征（**只读继承父级 `dl`，严禁对其调用 `selection.set`，否则抛 Java 异常**） | 自动继承 `[3, 4]` | 自动继承 `[1]` | 自动继承 `[1]` |
| **3. 达西流 `dl`** | `dl.feature('inl1')` | Editable (1D) | **一段外筛网主再生风入口**：法向进气速度 `U0 = Velocity_Inward` | Active: `1`<br>Sel: `[13]` | **REBIND**:<br>`.selection.set([4])` | **REBIND**:<br>`.selection.set([4])` |
| **3. 达西流 `dl`** | `dl.feature('out2')` | Editable (1D) | **真正的一段内筛网集气出口**：母本中绑定 `Boundary 8` 并设 `p0 = bndsim1(p)` 与二段耦合 | Active: `1`<br>Sel: `[8]` | **REBIND & MODIFY**:<br>绑 `[1]`, 设 `p0 = '0[Pa]'` | **REBIND & MODIFY**:<br>绑 `[1]`, 设 `p0 = '0[Pa]'` |
| **3. 达西流 `dl`** | `dl.feature('out1')` | Editable (1D) | **二段内筛网出口**（母本绑 `Boundary 6`，`p0 = P_abs`；**切勿因名字带 1 而误认为是一段出口！**） | Active: `1`<br>Sel: `[6]` | **DEACTIVATE**:<br>`.active(false)` | **DEACTIVATE**:<br>`.active(false)` |
| **3. 达西流 `dl`** | `dl.feature('inl2')` | Editable (1D) | **二段外筛网补充风入口**（母本绑 `Boundary 11`） | Active: `1`<br>Sel: `[11]` | **DEACTIVATE**:<br>`.active(false)` | **DEACTIVATE**:<br>`.active(false)` |
| **4. 气相场 `tds`** | `model.physics('tds')` | Editable (2D) | **气相稀物质传递父物理场**：对流速度直接耦合达西流 `root.comp1.dl.u`，求解氧气浓度 `c_O2` | Active: `1`<br>Sel: `[3, 4]` | **REBIND**:<br>`.selection.set([1])` | **REBIND**:<br>`.selection.set([1])` |
| **4. 气相场 `tds`** | `tds.feature('reac1')` | Editable (2D) | **气相烧焦耗氧反应项** (`R_c_O2 = -rA`)：**几何删除后会静默退化为 `[]`，必须显式二次锚定！** | Active: `1`<br>Sel: `[3, 4]` | **REBIND**:<br>`.selection.set([1])` | **REBIND**:<br>`.selection.set([1])` |
| **4. 气相场 `tds`** | `tds.feature('in1')` | Editable (1D) | 一段外壁氧气进料边界 (`c0 = c_O2_0`) | Active: `1`<br>Sel: `[13]` | **REBIND**:<br>`.selection.set([4])` | **REBIND**:<br>`.selection.set([4])` |
| **4. 气相场 `tds`** | `tds.feature('out1')` | Editable (1D) | 内筛网气相出流边界 | Active: `1`<br>Sel: `[6, 8]` | **REBIND**:<br>`.selection.set([1])` | **REBIND**:<br>`.selection.set([1])` |
| **4. 气相场 `tds`** | `tds.feature('in2')`<br>`tds.feature('pc1')` | Editable (1D) | 二段折返补氧入口（含 `aveop2(c_O2)` 强耦合公式）及跨段周期性条件 | Active: `1` / `0`<br>Sel: `[11]` / `[9,10]` | **DEACTIVATE**:<br>`.active(false)` | **DEACTIVATE**:<br>`.active(false)` |
| **5. 固相场 `tds2`** | `model.physics('tds2')` | Editable (2D) | **固相催化剂伪流体传递父物理场**：以极小扩散系数 `D_c_C = 1e-15` 模拟固体颗粒重力平推下落 | Active: `1`<br>Sel: `[3, 4]` | **REBIND**:<br>`.selection.set([1])` | **REBIND**:<br>`.selection.set([1])` |
| **5. 固相场 `tds2`** | `tds2.feature('cdm1')` | **Locked** | **固相平推对流主方程**：控制催化剂沿 $-z$ 方向下落速度矢量 `u` | `u = {'0','0','z_velocity'}`<br>(常数流速) | 保持常数流速<br>`{'0','0','z_velocity'}` | **MODIFY EXPR**:<br>`.set('u',{'0','0','u_solid_z'})` |
| **5. 固相场 `tds2`** | `tds2.feature('reac1')` | Editable (2D) | **固相烧焦消碳反应项** (`R_c_C = -rA`)：**几何删除后会静默退化为 `[]`，必须显式二次锚定！** | Active: `1`<br>Sel: `[3, 4]` | **REBIND**:<br>`.selection.set([1])` | **REBIND**:<br>`.selection.set([1])` |
| **5. 固相场 `tds2`** | `tds2.feature('in1')`<br>`tds2.feature('out1')` | Editable (1D) | 顶面待生剂落料入口 (`c0 = c_C_0`) 与底面再生剂出料口 | Sel: `[14]` (顶)<br>Sel: `[2]` (二段底) | **REBIND**:<br>`in1->[3]`, `out1->[2]` | **REBIND**:<br>`in1->[3]`, `out1->[2]` |
| **5. 固相场 `tds2`** | `tds2.feature('pc1')` | Editable (1D) | 一段底面与二段顶面之间的催化剂跨段周期性传递边界 | Active: `1`<br>Sel: `[7, 9]` | **DEACTIVATE**:<br>`.active(false)` | **DEACTIVATE**:<br>`.active(false)` |
| **6. 传热场 `ht`** | `model.physics('ht')`<br>`ht.feature('porous1')` | Editable (2D) | **多孔介质局部热非平衡 (LTNE) 双温传热场**：分别求解固相温度 `ht.porous.pm.T` 与气相温度 `ht.porous.fluid.T`，捕捉颗粒表面飞温 | Active: `1`<br>Sel: `[3, 4]` | **REBIND**:<br>`.selection.set([1])` | **REBIND**:<br>`.selection.set([1])` |
| **6. 传热场 `ht`<br>(第 1 层空壳)** | `ht.feature('hs1')`, `ifl1`, `ifl2`, `ofl1`, `temp1` | Editable | **LTNE 模式下的顶层废弃空壳节点**（在母本中 `Sel: []` 且 `Q0=0`，**严禁在此处绑定热源或温度边界！**） | Sel: `[]` (无效空壳) | **IGNORE** (勿动) | **IGNORE** (勿动) |
| **6. 传热场 `ht`<br>(第 3 层气相)** | `ht.porous1.fluid1.ifl1` | Editable (1D) | **真正生效的第 3 层一段进气温度边界** (`Tustr = T_gas_in1`) | Active: `1`<br>Sel: `[13]` | **REBIND**:<br>`.selection.set([4])` | **REBIND**:<br>`.selection.set([4])` |
| **6. 传热场 `ht`<br>(第 3 层气相)** | `ht.porous1.fluid1.ifl2` | Editable (1D) | **真正生效的第 3 层二段进气温度边界** (`Tustr = T_bed2_Top_exp`) | Active: `1`<br>Sel: `[11]` | **DEACTIVATE**:<br>`.active(false)` | **DEACTIVATE**:<br>`.active(false)` |
| **6. 传热场 `ht`<br>(第 3 层气相)** | `ht.porous1.fluid1.ofl1` | Editable (1D) | **真正生效的第 3 层内筛网气相出流边界** | Active: `1`<br>Sel: `[6, 8]` | **REBIND**:<br>`.selection.set([1])` | **REBIND**:<br>`.selection.set([1])` |
| **6. 传热场 `ht`<br>(第 3 层固相)** | `ht.porous1.pm1.hs1` | Editable (2D) | **真正生效的第 3 层固相烧焦放热源** (`Q0 = rA * 393500 [J/mol]`，直接加熱催化剂骨架) | Active: `1`<br>Sel: `[3, 4]` | **REBIND**:<br>`.selection.set([1])` | **REBIND**:<br>`.selection.set([1])` |
| **6. 传热场 `ht`<br>(第 3 层固相)** | `ht.porous1.pm1.temp1` | Editable (1D) | **真正生效的第 3 层顶面待生催化剂入口温度** (`T0 = T_solid_in`) | Active: `1`<br>Sel: `[14]` | **REBIND**:<br>`.selection.set([3])` | **REBIND**:<br>`.selection.set([3])` |
| **6. 传热场 `ht`** | `ht.feature('pc1')`<br>`ht.feature('pc2')` | Editable (1D) | 一、二段交界处的固相/气相跨段周期性热连续条件 | Active: `1`<br>Sel: `[7, 9]` | **DEACTIVATE**:<br>`.active(false)` | **DEACTIVATE**:<br>`.active(false)` |
| **7. 网格层** | `mesh1.feature('map1')` | Editable (2D) | **映射四边形网格主特征**：母本显式绑定 `[3, 4]`，删几何后退化为 `[]`（**漏绑会导致生成 0 网格、`DOFs = 0`！**） | Active: `1`<br>Sel: `[3, 4]` | **REBIND**:<br>`.selection.set([1])` | **REBIND**:<br>`.selection.set([1])` |
| **7. 网格层** | `mesh1.feature('edg1')`<br>`mesh1.feature('copy1')` | Editable | 母本边分布与跨段网格复制节点 | Active: `1`<br>Sel: `[8]`, `3->4` | **DEACTIVATE**:<br>`.active(false)` | **DEACTIVATE**:<br>`.active(false)` |

---

## 三、 四阶段门禁自动化流水线与无头执行规范 (4-Stage Gate Pipeline & SOP)

Agent 接手任何模型改构任务时，严禁把本文档仅当作报错后的“错题本”，必须正向严格执行以下 **4 个阶段门（Stage Gates）**：

### Stage 0：环境收敛与双进程常驻看护 (`run_job.ps1`)
1. **唯一工作目录**：所有脚本、日志、临时模型统一在 `d:\资料-重整\学习资料\重整再生器\tmp\ds_benchmark_workspace\` 中执行。
2. **常驻服务复用与防拦截调用**：通过 `run_job.ps1` 自动探测 `2036` 端口并调用 MATLAB，Windows 终端调用时**必须附加 `-ExecutionPolicy Bypass`**：
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\run_job.ps1 -ScriptBaseName <脚本名(不含.m)>
   ```
3. **Server 假死冷重置三步法**：若遇 `Connection refused`，严禁盲目重试，立即执行：
   ```powershell
   Stop-Process -Name "*comsolmphserver*" -Force -ErrorAction SilentlyContinue; Start-Sleep -Seconds 2
   Start-Process "D:\COMSOL60\Multiphysics\bin\win64\comsolmphserver.exe" -ArgumentList "-port 2036 -silent" -WindowStyle Hidden; Start-Sleep -Seconds 5
   ```

### Stage 1：母本 3 级模型树一次性全量展开探查（耗时 ~10s）
若面对未知母本或需核对内部契约，第一步必须运行以下**全量 3 级递归探查标准模板**（严禁分十几个碎脚本零敲碎打，也严禁向人类询问母本长什么样）：
```matlab
% 1. 全局参数 (注意方法名为 varnames 而非 parnames)
pnames = model.param.varnames;
for i = 1:length(pnames)
    pn = char(pnames(i));
    fprintf('Param %-18s = %-25s | Val: %-12g | %s\n', pn, char(model.param.get(pn)), model.param.evaluate(pn), char(model.param.descr(pn)));
end
% 2. 派生变量组 (Variables)
vtags = model.variable.tags;
for i = 1:length(vtags)
    vnode = model.variable(char(vtags(i)));
    vnames = vnode.varnames;
    for j = 1:length(vnames)
        vn = char(vnames(j));
        fprintf('Var %-18s = %-45s | %s\n', vn, char(vnode.get(vn)), char(vnode.descr(vn)));
    end
end
% 3. 几何、耦合算子与材料域绑定 (Geometry, Coupling Operators & Materials)
gtags = model.geom('geom1').feature.tags;
ctags = model.cpl.tags;
for i = 1:length(ctags)
    ct = char(ctags(i)); cnode = model.cpl(ct);
    ents = []; try ents = cnode.selection.entities; catch; end
    fprintf('Cpl %-10s | Type: %-18s | Active: %d | Sel: [%s]\n', ct, char(cnode.getType), cnode.isActive, num2str(ents'));
end
mattags = model.material.tags;
for i = 1:length(mattags)
    mt = char(mattags(i)); mnode = model.material(mt);
    fprintf('Material %-10s | Label: %-25s | Sel: [%s]\n', mt, char(mnode.label), num2str(mnode.selection.entities(mnode.selection.dimension)'));
end
% 4. 物理场及一/二/三级子特征递归展开 (Physics & 1st/2nd/3rd-Level Subfeatures)
ptags = model.physics.tags;
for i = 1:length(ptags)
    pt = char(ptags(i)); pnode = model.physics(pt);
    fprintf('Physics %s (Domains: [%s])\n', pt, num2str(pnode.selection.entities(pnode.selection.dimension)'));
    ftags = pnode.feature.tags;
    for j = 1:length(ftags)
        ft = char(ftags(j)); fnode = pnode.feature(ft);
        dim1 = -1; ents1 = []; try dim1 = fnode.selection.dimension; ents1 = fnode.selection.entities(dim1); catch; end
        fprintf('  Feature %-10s | Type: %-22s | Active: %d | Dim: %d | Sel: [%s]\n', ft, char(fnode.getType), fnode.isActive, dim1, num2str(ents1'));
        stags = []; try stags = fnode.feature.tags; catch; end
        for k = 1:length(stags)
            st = char(stags(k)); snode = fnode.feature(st);
            dim2 = -1; ents2 = []; try dim2 = snode.selection.dimension; ents2 = snode.selection.entities(dim2); catch; end
            fprintf('    Sub2 %-11s | Type: %-22s | Active: %d | Dim: %d | Sel: [%s]\n', st, char(snode.getType), snode.isActive, dim2, num2str(ents2'));
            ttags = []; try ttags = snode.feature.tags; catch; end
            for m = 1:length(ttags)
                tt = char(ttags(m)); tnode = snode.feature(tt);
                dim3 = -1; ents3 = []; try dim3 = tnode.selection.dimension; ents3 = tnode.selection.entities(dim3); catch; end
                fprintf('      Sub3 %-9s | Type: %-22s | Active: %d | Dim: %d | Sel: [%s]\n', tt, char(tnode.getType), tnode.isActive, dim3, num2str(ents3'));
            end
        end
    end
end
% 5. 网格特征及其选择集与边界坐标包围盒 (Mesh & Boundary Coords)
mtags = model.mesh('mesh1').feature.tags;
for i = 1:length(mtags)
    mt = char(mtags(i)); mnode = model.mesh('mesh1').feature(mt);
    ents = []; try ents = mnode.selection.entities(mnode.selection.dimension); catch; end
    fprintf('Mesh %-10s | Type: %-18s | Active: %d | Sel: [%s]\n', mt, char(mnode.getType), mnode.isActive, num2str(ents'));
end
for b = 1:model.geom('geom1').getNBoundaries
    coords = mphgetcoords(model, 'geom1', 'boundary', b);
    fprintf('Boundary %2d: r in [%.4f, %.4f], z in [%.4f, %.4f]\n', b, min(coords(1,:)), max(coords(1,:)), min(coords(2,:)), max(coords(2,:)));
end
```

### Stage 2：拓扑改构与“四层显式重锚定”静态审计
按照第二章第 3 节的契约矩阵完成：
1. **注入参数与连续速度场公式**（`param` + `var1`）；
2. **停用跨段算子與网格复制**（`aveop1, aveop2, bndsim1, bndsim2, intop1, edg1, copy1`）；
3. **几何替换 (`pol1`) 与坐标校验 (`geom.run`)**；
4. **四层显式重锚定**（1. `material('pmat2')` $\to$ 2. 父物理场与 `tds/tds2.reac1`、`ht.porous1` $\to$ 3. 第 3 层 `ht.porous1.fluid1.*` 与 `pm1.*` $\to$ 4. `mesh1.feature('map1')`）。

### Stage 3：计算效率优先的稀疏网格快速求解（控制在 10 秒级）
- **核心效率原则**：在模型结构修改、拓扑验证与批量采样阶段，**无需追求加密网格无关性，优先保证计算效率**（例如在云南圆台模型中，网格加密到 12,492 单元耗时 36 秒，与稀疏网格相比并不会改变物理场收敛精度）。
- **稀疏网格调优方法**：
  在执行 `model.mesh('mesh1').run` 前，将默认网格尺寸 `size` 由较细（`hauto = 3`）调为常规或较粗（如 `model.mesh('mesh1').feature('size').set('hauto', 5)` 或 `6`），将映射网格单元数控制在 `1,500 ~ 3,000` 个左右，使单次 `sol1.runAll` 求解耗时稳定在 **5 ~ 10 秒**以内。
- **求解器清理与执行**：
  ```matlab
  model.sol('sol1').clearSolution;  % 仅对 sol1 调用，严禁对 std1 调用！
  model.sol('sol1').feature('s1').feature('se1').set('maxsegiter', 200);
  model.sol('sol1').feature('s1').feature('se1').feature('ssDef').set('subdamp', 0.8);
  model.sol('sol1').runAll;
  ```

### Stage 4：双重数值核验与干净归档
1. **清理失效绘图组**：几何切除后，母本遗留的 `pg1..pg16` 仍引用旧实体，可通过循环 `model.result.remove(tag)` 清理，防止后处理管线报 `Variable refers to an object which is no longer in the model`。
2. **解向量与物理场双重对账**：
   - 检查 `length(model.sol('sol1').getU) > 0`（确认非空解）；
   - 使用 `mpheval` 核验 6 项核心物理指标：气相温度 `ht.porous.fluid.T`、固相温度 `ht.porous.pm.T`（存在明显烧焦放热温升峰值 ~510 °C）、焦炭质量分数 `mass_frac_C`（由入口 `0.038` 向底部平稳递减）、氧气浓度 `c_O2`、床层压降 `p`、以及变截面固相下落速度 `u_solid_z`（顶底流速比精确反比于环隙面积比）。

---

## 四、 历史弯路复盘与零弯路硬性护栏 (Retrospective & Zero-Detour Rules)

### 常见致命陷阱速查表 (Troubleshooting Lookup)

| 报错信息或异常现象 | 真实底层根因 (Root Cause) | 标准修复动作 (Exact Fix) |
| :--- | :--- | :--- |
| **`PSSecurityException: UnauthorizedAccess`** | Windows PowerShell 默认禁止执行 `.ps1` 脚本 | 调用时附加 `powershell -ExecutionPolicy Bypass -File .\run_job.ps1 ...` |
| **`Connection refused: Failed to connect to server`** | 前序 MATLAB 退出后 COMSOL Server 单会话假死 | 强杀 `*comsolmphserver*` 进程，等待 2s 后重新后台拉起 2036 端口 |
| **`方法、属性或字段 'parnames' 无法识别`** | 臆想 API 方法名 | 提取参数名统一使用 `model.param.varnames` |
| **`Selection is not editable (不可编辑选择)`** | 试图直接修改 `dl.porous1` 或 `tds.cdm1` 等锁定继承子节点的选择集 | 只在父物理场（`model.physics('dl').selection.set([1])`）修改域选择，不碰锁定子节点 |
| **`算子 aveop1 的源选择必须非空`** | 删除二段/一段旧几何后，跨段耦合算子源边界变为空集 `[]` | 在删除几何前显式停用：`model.cpl('aveop1').active(false)`（同理停用 `aveop2, bndsim1, bndsim2`） |
| **`在方程残余矢量中找到未定义的值 (NaN/Inf)`** | 停用了二段进料，但物理场作用域仍包含二段（Domain 3），形成无源奇异孤岛 | 将所有父物理场（`dl, tds, tds2, ht`）的域选择集严格收缩至目标单段域 |
| **`未定义“多孔基体 1”所需的材料属性“kappa”`** | 删除旧矩形后，多孔材料 `model.material('pmat2')` 的选择集从 `[3, 4]` 退化为 `[]` | 显式重绑材料域：`model.material('pmat2').selection.set([1])` |
| **求解 3 秒瞬间结束，且 `length(getU) = 0` (`DOFs = 0`)** | 删除旧矩形后，映射网格 `mesh1.feature('map1')` 选择集从 `[3, 4]` 退化为 `[]`，生成了 0 个网格单元 | 停用 `edg1, copy1`，显式重绑网格域：`model.mesh('mesh1').feature('map1').selection.set([1])` |
| **求解收敛但全场无耗氧、无温升（冷态假收敛）** | 删除旧矩形后，`tds.reac1`、`tds2.reac1` 及第 3 层 `ht.porous1.pm1.hs1` 选择集静默退化为 `[]` | 严格按第二章第 3 节契约表，对二级 `reac1` 和第 3 层 LTNE `ht.porous1.fluid1/pm1.*` 逐一重绑 |
| **催化剂在床层前 1.5m 过早烧尽或转化率失真** | 几何放大后未同步更新 6 大工业进料，或圆台变截面仍沿用常数 `z_velocity` | 同步注入真实 DCS 进料，并将 `tds2.cdm1` 速度设为高度自适应变量 `{'0','0','u_solid_z'}` |
| **`Variable refers to an object which is no longer in the model`** | 残留的 16 个旧绘图组 (`PlotGroups`) 仍引用已删除的二段实体 | 求解前清理旧绘图组：`for tag = model.result.tags, model.result.remove(char(tag)); end` |

### 零弯路硬性准则 14 条 (14 Zero-Detour Rules)
1. **唯一知识源与唯一工作区**：以本 `SKILL.md` 为唯一行动指南，所有脚本与模型文件严格收敛在 `d:\资料-重整\学习资料\重整再生器\tmp\ds_benchmark_workspace\`。
2. **向人类索要数据用“工厂语言填表”**：缺数据时按第一章采集表询问设备尺寸与 DCS 工艺值，由 Agent 自动换算，严禁让人类手算或询问 COMSOL 内部节点名。
3. **调度唯一采用 `run_job.ps1`（带 `-ExecutionPolicy Bypass`）**：严禁裸跑失去看护的命令，遇端口假死立即强杀冷重启。
4. **接手未知母本必先跑 3 级全量探查**：一次脚本展开参数、变量、算子、材料、1~3 级物理场子特征、网格选择集与边界坐标包围盒，严禁碎片化盲测。
5. **多构型/多策略按表切换**：根据目标构型（`Type-1/2/3/4`）与任务性质，在“一步直达手术法”、“两步渐进解耦法”与“坐标框选从零构建法”中择优执行。
6. **父物理场统领锁定域**：遇到 `Selection is not editable` 的继承子节点，统一在父物理场下达 `selection.set`。
7. **真切除旧几何，拒用物理场屏蔽妥协**：切除废弃几何实体，停用全部孤立耦合算子，用 `mphgetcoords` 核实新边界编号。
8. **变截面必设连续守恒流速**：圆台或变径床层必须使用随高度 $z$ 变化的解析速度场 `u_solid_z(z)`，保证各截面固相质量通量守恒。
9. **改构必清旧解 (`model.sol('sol1').clearSolution`)**：严禁对 `model.study('std1')` 调用不存在的 `clearSolution`。
10. **单次脚本单次求解**：所有拓扑修改、参数写入与重锚定全部完成后，全脚本只执行唯一一次 `model.sol('sol1').runAll`。
11. **几何替换必做“四层显式重锚定”**：(1) 材料 `pmat2` $\to$ (2) 父物理场与 `tds/tds2.reac1`、`ht.porous1` $\to$ (3) 第 3 层 LTNE `ht.porous1.fluid1.*` 与 `pm1.*` $\to$ (4) 映射网格 `mesh1.map1`。
12. **同名边界严对契约表**：牢记母本中 `dl.out2` 才是一段出口、`dl.out1` 是二段出口；真正的热源是 `ht.porous1.pm1.hs1` 而非顶层空壳 `ht.hs1`。
13. **效率优先，稀疏网格快速迭代**：建模改构与调试阶段无需追求加密网格无关性，优先调疏网格（如 `hauto = 5`）将单次求解压在 10 秒以内。
14. **双重数值对账与清理归档**：清理失效旧 `PlotGroups`，同时校验 `length(getU)` 与 `mpheval` 物理场极值分布，确保数值与物理机理双重自洽。
