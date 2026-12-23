---
name: comsol-livelink
description: >-
  Use this skill whenever working with COMSOL, MATLAB LiveLink, or regenerating reactor models. Enforces the headless SOP, 2036 port checking, two-step decoupling, safe geometric surgery, and deep property extraction.
---
# AI 驱动 MATLAB LiveLink 控制 COMSOL 建模与数据提取操作指南 (SOP)

> **文档目的**：规范 AI (Agent) 调度 MATLAB LiveLink 控制 COMSOL 反应器模型的无头自动化标准流程。实事求是记录踩坑复盘，建立系统性防错机制，剥离不可行的空中楼阁，指导稳健的工业模型改构、参数扫描与数据提取。

---

## 一、 无头自动化标准操作流程 (Standard Operating Procedure)

### 1. 物理环境与工作目录收敛原则
所有脚本生成、临时数据、日志及模型中转，**严格统一在当前工作区的隔离中转区 `d:\资料-重整\学习资料\重整再生器\tmp\` 执行**，严禁在 C 盘根目录或外部临时目录随意生成文件。

### 2. 调度执行机制：双进程常驻看护架构（消灭冷启动时间黑洞）
- **现象与沉痛反思**：每次执行脚本都使用 `matlab.exe -batch`，导致每次都要花费 15~25 秒进行 JVM 冷启动、图形库加载和 LiveLink 端口握手；查几个属性就耗费数分钟，是运行极慢的头号元凶。
- **强制规程（双 if 常驻复用）**：
  COMSOL Server 与 MATLAB 必须全部采用**“未拉起才拉起、已存在则毫秒级复用”**的常驻守护进程模式。

常驻看护标准 `run_job.ps1` 模板：
```powershell
param (
    [Parameter(Mandatory=$true)][string]$ScriptBaseName
)

$WorkDir = "d:\资料-重整\学习资料\重整再生器\tmp"
Set-Location $WorkDir

# 1. COMSOL Server 常驻检查 (端口 2036)
$port = Get-NetTCPConnection -LocalPort 2036 -ErrorAction SilentlyContinue
if (-not $port) {
    Write-Host "[SOP] Port 2036 not active. Starting COMSOL Server..."
    Start-Process -FilePath "D:\COMSOL60\Multiphysics\bin\win64\comsolmphserver.exe" -ArgumentList "-port 2036 -silent" -WindowStyle Hidden
    Start-Sleep -Seconds 5
}

# 2. 任务分发与执行 (单次脚本耗时严格控制在 10 秒左右，消灭重复冷启动)
$scriptPath = Join-Path $WorkDir "$ScriptBaseName.m"
Write-Host "[SOP] Executing MATLAB script: $scriptPath"
$matlab = "D:\MATLAB\R2022b\bin\matlab.exe"
& $matlab -batch "run('$scriptPath');"
```
- **终端调用强制语法（防 PowerShell 执行策略拦截）**：
  Windows 默认禁止直接执行 `.ps1` 脚本（会报 `PSSecurityException: UnauthorizedAccess`），调用 `run_job.ps1` 时**必须显式附加 `-ExecutionPolicy Bypass`**：
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\run_job.ps1 -ScriptBaseName <脚本名(不含.m)>
  ```

### 3. 解清除与求解器刷新标准规程 (Clear Solution SOP)
- **现象**：修改几何实体或边界后，求解器 `sol1` 依然残留被删除坐标的有限元方程组，导致产生“空方程（Empty rows）”或解为空（`size = 0`）。
- **根因机制**：COMSOL 求解器序列记录了方程编译时的 DOF 拓扑，直接调用 `runAll` 不会自动重置已删除实体的残余方程。
- **强制规程**：
  1. 几何修改或域拓扑改变后，**必须显式清除旧解**：
     ```matlab
     model.sol('sol1').clearSolution;  % 仅在解序列 sol1 节点上调用 clearSolution，清除残余矩阵与自由度缓存
     % 注意：model.study('std1') 没有 clearSolution 方法，严禁对 StudyClient 调用！
     ```
  2. 严禁在单次脚本里盲目堆砌多遍无关求解，修改参数、停用算子与删除实体属于拓扑编辑，中间不需要反复求解，修改完成后**只执行唯一一次 `model.sol('sol1').runAll;`**。

### 3.1 后台 Server 生命周期防假死与冷重置规程（反思翻车点）
- **现象**：前序 MATLAB 任务退出后，COMSOL Server 处于单会话关闭状态，端口虽未完全释放，但新请求会报 `Connection refused: Failed to connect to server`。
- **强制规程**：若调用 MATLAB 出现 `Connection refused`，**严禁盲目重试**。必须执行冷重置三步法：
  1. 强杀残留进程：`Stop-Process -Name "*comsolmphserver*" -Force -ErrorAction SilentlyContinue`
  2. 等待端口释放（2 秒）；
  3. 全新拉起常驻服务：`Start-Process "D:\COMSOL60\Multiphysics\bin\win64\comsolmphserver.exe" -ArgumentList "-port 2036 -silent" -WindowStyle Hidden`，等待 5 秒进入就绪态。

### 4. COMSOL Java API 防臆想与全量模型树一键展开探查规范
- **现象**：凭空猜测 API 方法（如把 `LocalSelectionClient` 猜成 `.nodes`，把 `ExprClient` 猜成 `.variables`，把 `model.param.varnames` 猜成 `.parnames`），导致脚本中途崩溃；或遇到未知母本时向人类询问内部变量名，而非自己用脚本一次性展开。
- **强制规程**：
  1. **实体提取安全语法**：
     - 物理场/材料/网格特征选择集：使用 `node.selection.entities(node.selection.dimension)`（包裹在 `try-catch` 中）；
     - 耦合算子选择集（`LocalSelectionClient`）：只允许调用 `model.cpl(c).selection.entities`；
  2. **未知对象先查方法**：在编写复杂提取代码前，如果不确定 API，先用 `methods(obj)` 打印方法列表，严禁大规模跑未经验证的链式调用。
  3. **母本模型树一次性全量展开标准代码模板**（接手任何母本的第一步必须运行此探查，严禁盲改或问人类母本长什么样）：
     ```matlab
     % 1. 全局参数 (Parameters: 注意方法名为 varnames 而非 parnames)
     pnames = model.param.varnames;
     for i = 1:length(pnames)
         pn = char(pnames(i));
         fprintf('Param %-18s = %-25s | %s\n', pn, char(model.param.get(pn)), char(model.param.descr(pn)));
     end
     % 2. 派生变量组 (Variables)
     vtags = model.variable.tags;
     for i = 1:length(vtags)
         vnode = model.variable(char(vtags(i)));
         vnames = vnode.varnames;
         for j = 1:length(vnames)
             vn = char(vnames(j));
             fprintf('Var %-18s = %-40s | %s\n', vn, char(vnode.get(vn)), char(vnode.descr(vn)));
         end
     end
     % 3. 几何、耦合算子与材料域绑定 (Geometry, Coupling Operators & Materials)
     gtags = model.geom('geom1').feature.tags;
     ctags = model.cpl.tags;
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
             % 展开第 2 层与第 3 层子特征 (如 ht.porous1.fluid1.ifl1 / pm1.hs1)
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
     % 5. 网格特征及其选择集、求解器序列与边界坐标包围盒 (Mesh, Solver & Boundary Coords)
     mtags = model.mesh('mesh1').feature.tags;
     for i = 1:length(mtags)
         mt = char(mtags(i)); mnode = model.mesh('mesh1').feature(mt);
         ents = []; try ents = mnode.selection.entities(mnode.selection.dimension); catch; end
         fprintf('Mesh %-10s | Type: %-18s | Active: %d | Sel: [%s]\n', mt, char(mnode.getType), mnode.isActive, num2str(ents'));
     end
     soltags = model.sol('sol1').feature.tags;
     ```

---

## 二、 工业模型外科手术式解耦重构两步法 (Two-Step Decoupling Methodology)

为避免从零敲代码遗漏几十个参数与耦合节点，确立以收敛模型为母本的**两步重构法**（或在全量探查清楚四层绑定关系后，直接一步完成几何替换与四层重锚定）：

### 1. 第一步：工艺边界注入与物理场自洽（消除物理假发散）
在不动内部复杂拓扑与网格的前提下，优先将新工况的 6 大真实工业进料条件（气固两相流量、温度、浓度）写入模型并求解：
- 解决几何放大后流速过慢、催化剂过早烧尽的问题；
- 验证全床层反应区平稳过渡，消除下游零浓度悬崖与负数奇异，为后续结构解耦打下收敛底座。

### 2. 第二步：分层外科手术式拓扑剥离（彻底解绑旧结构）
标准解耦剥离操作顺序（必须严格按层级执行，防止链式报错）：
1. **边界条件独立化**：将一段出流边界（如达西流内中心管出口）由跨段映射算子改写为独立出流压力边界（如 `p0 = 0`）；
2. **停用冗余进料与跨段周期性条件**：停用二段气相进料（`tds.in2`、`ht.porous1.fluid1.ifl2`）与跨段周期性边界（`tds.pc1`、`tds2.pc1`、`ht.pc1`、`ht.pc2`）；
3. **停用跨段映射算子与镜像网格**：停用 `aveop1`、`aveop2`、`bndsim1`、`bndsim2` 及网格边分布 `edg1`、复制节点 `copy1`；
4. **父物理场作用域收缩**：将各大物理场（`dl`、`tds`、`tds2`、`ht`）的域选择集（Domains）严格收缩为单段目标域（如单实体化后的 Domain 1），彻底剔除悬空的二段几何域；
5. **网格重构与分离求解器调优**：重新绑定 `mesh1.map1` 域选择集并执行 `mesh1.run`，适当放宽分离式求解器迭代步并采用稳健阻尼（`subdamp = 0.8`），完成稳态解算。

### 3. 真实圆台变径几何与四层显式重锚定规范
工业单段移动床内筛网通常为上宽下窄的圆台斜面，重构真实变径模型时应遵循：
1. **几何截面梯形多边形化**：将原矩形与辅助线实体（`r1, r2, r3, ls1, ls2`）全部移除，创建四边形 `Polygon`（`pol1`，表坐标定义四角点：底内 `[0.75, 0]`、底外 `[1.25, 0]`、顶外 `[1.25, 4.84]`、顶内 `[1.00, 4.84]`）；
2. **坐标逆向核实边界编号**：执行 `geom1.run` 后，用 `mphgetcoords(model, 'geom1', 'boundary', b)` 核实 4 条边界坐标包围盒：
   - 边界 1：内锥斜面（气相出流口，`r: 0.75 -> 1.00 m, z: 0 -> 4.84 m`）
   - 边界 2：环形底面（催化剂出料口，`z = 0 m, r: 0.75 -> 1.25 m`）
   - 边界 3：环形顶面（催化剂进料口，`z = 4.84 m, r: 1.00 -> 1.25 m`）
   - 边界 4：直筒外壁（烧焦气进气口，`r = 1.25 m, z: 0 -> 4.84 m`）
3. **变截面质量守恒连续速度场**：由于环形截面积随高度变化，固相下落速度严禁写死为常数，必须通过局部坐标变量 `z` 定义质量守恒速度场：
   - `R_in_local = R_in_bot + (R_in_top - R_in_bot) * (z / H_bed)`
   - `A_cross_local = pi * (R_out^2 - R_in_local^2)`
   - `u_solid_z = -(M_cat) / (rho_b * A_cross_local)`
   并将固相组分传递方程（`tds2.cdm1` 的 `u` 设为 `{'0', '0', 'u_solid_z'}`）与该高度自适应速度场严格绑定。
4. **物理删除旧几何后的“四层显式重锚定”硬性清单**（缺任何一层都会导致报错或假收敛）：
   - **第一层（材料域）**：`model.material('pmat2').selection.set([1])`（防止多孔基体材料失联报 `kappa` 未定义）；
   - **第二层（父物理场与二级反应/多孔主特征）**：`dl/tds/tds2/ht` 设为 `[1]`，同时显式设置 `tds.feature('reac1').selection.set([1])`、`tds2.feature('reac1').selection.set([1])`、`ht.feature('porous1').selection.set([1])`；
   - **第三层（`ht.porous1` 下的第 3 层 LTNE 气固子特征）**：
     - `ht.feature('porous1').feature('fluid1').feature('ifl1').selection.set([4])`（一段进气温度）
     - `ht.feature('porous1').feature('fluid1').feature('ifl2').active(false)`（停用二段进气温度）
     - `ht.feature('porous1').feature('fluid1').feature('ofl1').selection.set([1])`（内锥气相出流）
     - `ht.feature('porous1').feature('pm1').feature('hs1').selection.set([1])`（固相烧焦放热源）
     - `ht.feature('porous1').feature('pm1').feature('temp1').selection.set([3])`（顶面固相进料温度）
   - **第四层（映射网格域）**：停用 `edg1` 与 `copy1`，显式执行 `model.mesh('mesh1').feature('map1').selection.set([1])`（防止网格域为空生成 0 网格导致 `DOFs = 0`）。

---

## 三、 过程中的弯路与错误复盘 (Retrospective)

### 1. 将妥协保活方案当成通用准则（致命思维误区）
- **现象**：早期将“几何修改优先采用参数化跟随延伸”总结为推荐方案。
- **反思纠正**：这完全是旧模型两段耦合算子强行保活的妥协产物，严重违背了单段反应器的物理真实构型。后续绝不能把妥协当经验。

### 2. 逆向目标的严重脱靶（未看清当前真正基准）
- **现象**：在要求解析上周已跑通的“云南单段圆柱模型”时，AI 惯性地掉头去解析齐鲁两段旧模型的原始边界，完全偏离了真实意图。
- **反思纠正**：逆向解析前必须明确目标文件的版本归属，优先对准当前任务的核心资产。

### 3. 工艺边界与几何放大的严重脱节
- **现象**：前期将齐鲁几何强行拉大至云南尺寸后，催化剂循环量仍沿用旧值，进风量仅粗暴按几何比放大，导致固相下落流速极慢，催化剂在床层前 1.5 米即过早烧尽，下游大面积呈现零浓度死区。
- **反思纠正**：几何放大的同时，必须联动同步更新真实的工业 6 大进料边界（两相流量、两相浓度、两相温度），严防出现死区引发的数值奇异。

### 4. 停用进料后遗留无源悬空域导致残差出现未定义值 (NaN/Inf)
- **现象**：解绑二段算子与进料后，求解器直接报 `在方程残余矢量中找到未定义的值 (NaN/Inf)`。
- **根源机制**：物理场的作用域仍同时包含一段（Domain 4）和二段（Domain 3）。由于二段已被切断一切进风与进料，该区域退化为既无驱动又无通量的孤立悬空域，有限元组装方程直接奇异。
- **规避方案**：解耦不仅要停用算子，**必须同步将物理场的作用域收缩至目标单段域**，彻底切除无源几何域。

### 5. 试图直接编辑锁定子节点选择集引发 Java 异常 (Selection is not editable)
- **现象**：在 MATLAB 脚本中执行 `model.physics('dl').feature('porous1').selection.set([4])` 时，报 `Java exception: Selection is not editable (不可编辑选择)` 终止。
- **根源机制**：COMSOL 中多孔介质、传递迁移等主特征域选择属性默认锁定为“跟随并继承父物理场全部作用域”，底层 API 锁死禁止对子节点单独下达赋值。
- **规避方案**：**严禁强行修改被锁定的子特征选择集，统一在父物理场层级（如 `model.physics('dl').selection.set([4])`）下达域约束**，子节点将自动完成继承更新。

### 6. 物理场域屏蔽代替几何真切除（防御性残留妥协）
- **现象**：初期虽然在物理场层面上排除了二段域，但几何序列中依然保留着 `r2`、`r3`、`ls1`、`ls2` 等已废弃实体，导致模型打开后外观仍是两段式骨架。
- **根源机制**：AI 害怕真删几何会导致实体索引（Entity IDs）洗牌引发下游网格与算子雪崩。
- **规避方案**：真切除多余几何实体后，必须主动执行几何坐标逆向（`mphgetcoords`），获取重排后的真实边界编号（1~4）并显式重定向物理场边界，切勿以“物理场屏蔽”掩盖几何残留。

### 7. 几何真删除后遗留孤立算子报错（算子源选择为空）
- **现象**：真删除 `r2`、`r3` 后，编译方程求解时报错：`多物理场编译错误：算子 aveop1 的源选择必须非空`。
- **根源机制**：原本母本中的均值耦合算子 `aveop1` 绑定的源边界属于被删掉的二段实体。几何删除后该算子绑定的边界索引归零变为空集。
- **规避方案**：在切除几何实体前或重组物理场后，**必须将所有针对被删几何实体的孤立算子（如 `aveop1`, `aveop2` 等）显式注销或停用**。

### 8. 变截面流动将速度写死为常数引发通量不守恒
- **现象**：在由柱状转为台状多孔介质时，若依然沿用固定轴向速度 `z_velocity`，会导致固相质量通量沿流动方向不守恒，反应物停留时间与转化率严重失真。
- **规避方案**：必须依据连续性定理，将对流速度表达为高度坐标的显式解析函数 `u_z(z)`，确保各高度横截面质量通量严格相等。

### 9. 严禁碎片化试错盲测，遇到差异必须全量展开模型树直接比对
### 10. 几何真删除导致二/三级子特征选择集静默脱靶断裂（无反应或无传热）
- **现象**：切除矩形几何后，虽然在父物理场调用了 `selection.set([1])`，但内部的化学反应项 `tds.reac1`、`tds2.reac1` 以及局部热非平衡（LTNE）传热特征 `ht.porous1` 下的第 3 层子特征（`fluid1.ifl1`, `fluid1.ofl1`, `pm1.hs1`, `pm1.temp1`）的选择集被底层静默清空（退化为 `[]`）。若只重绑顶层 `ht.ifl1/hs1/temp1`（这些在 LTNE 模式下实际上是 `Sel: []` 的无效空壳），求解器算出的温度场完全失真。
- **根源机制**：在 COMSOL Java 底层中，具有独立实体选择的二/三级子节点在原几何实体被物理删除时不会随父级自动重新映射，而是直接失效清空为 `[]`。
- **规避方案**：任何几何实体替换后，**必须递归探查到第 3 层子特征，并对 `reac1`、`porous1` 及 `ht.porous1.fluid1.*` / `ht.porous1.pm1.*` 实施显式重锚定**。

### 11. 边界特征语义混淆（达西出流 dl.out1 与 dl.out2 拓扑冲突）
- **现象**：改构后误将内斜壁绑定在 `dl.out1`，导致气相出流与母本原有的背压设定产生冲突。
- **根源机制**：母本在两段结构中保留了 `out1`（二段常数背压）和 `out2`（一段出流），单段化时必须启用 `out2`（设独立 `p0 = 0`）并停用废弃的 `out1`。

### 12. 几何切除后残留图形组引发后处理 Java 崩溃
- **现象**：模型已完成求解并存在完整解向量，但调用 `mpheval(model, 'T')` 有时报 `Variable refers to an object which is no longer in the model` 崩溃。
- **根因机制**：母本残留的绘图组（`PlotGroups`）或失效算子引用了已删除的旧实体编号。
- **规避方案**：几何切除后若无需旧图，可清理失效 PlotGroups 或使用 `mpheval(model, {'T', 'ht.Ts', ...})` 配合 `model.sol('sol1').getU` 双重核验。

### 13. 几何真删除导致网格特征 `map1` 与材料 `pmat2` 选择集清空（引发 `DOFs = 0` 或 `kappa` 未定义）
- **现象**：删除 `r1..r3` 并新建多边形 `pol1` 后，直接运行 `mesh1.run` 和 `sol1.runAll`，要么在 3 秒内瞬间结束且 `length(getU) = 0`（`DOFs = 0` 空解），要么报错 `未定义“多孔基体 1”所需的材料属性“kappa”`。
- **根源机制**：母本中映射网格 `mesh1.feature('map1')` 和多孔材料 `model.material('pmat2')` 的作用域并非“所有域”，而是显式指定了旧域 `[3, 4]`。当旧矩形被物理删除后，这两个节点的选择集自动退化为 `[]`（空集）：`map1` 为空导致生成 0 个网格单元（从而产生 `DOFs = 0`），`pmat2` 为空导致新域 1 缺失多孔介质渗透率 `kappa`、导热系数与孔隙率。
- **规避方案**：物理替换几何实体后，**必须显式重绑材料域 `model.material('pmat2').selection.set([1])` 与网格域 `model.mesh('mesh1').feature('map1').selection.set([1])`（同时停用 `edg1` 与 `copy1`）**。

---

## 四、 零弯路操作硬性准则 (Zero-Detour Rules)

1. **唯一工作区收敛**：所有无头调用统一在 `d:\资料-重整\学习资料\重整再生器\tmp\` 执行，杜绝跨盘符或中文路径引发的系统故障。
2. **调度唯一采用 run_job.ps1**：废弃 `.bat`，由原生 PowerShell（附加 `-ExecutionPolicy Bypass`）实现进程看护、端口探测与执行。
3. **Server 假死必杀冷重启**：遇 `Connection refused` 立即强杀并全新冷启动，严禁盲目轮询死锁端口。
4. **严禁碎片化单点盲测**：接手母本或排查问题必须一次性全量展开模型树（含全局参数、变量、材料域、物理场 1~3 级子特征、网格选择集、边界坐标包围盒），如人类对照 GUI 树一样直观比对。
5. **稳健重构策略**：既可采用“两步法”（先注入真实进料工况，再切除拓扑），也可在完成全量 3 级模型树探查后直接一步执行几何替换与四层显式重锚定。
6. **父物理场统领锁定域**：遇到 `Selection is not editable` 的继承子节点，统一在父物理场调用 `selection.set`，不触碰锁定的继承子节点。
7. **实体真删除必清孤立算子**：在几何树删除多余实体后，必须清查并停用原绑定在被删实体上的算子（如 `aveop1, aveop2, bndsim1, bndsim2`），并重新提取边界坐标完成物理场对齐。
8. **变截面必设连续守恒流速**：任何变截面反应器床层，固相与气相对流速度严禁用固定常数，必须以空间坐标变量 `u_z_local(z)` 保证各截面质量通量严格守恒。
9. **改构必清旧解 (clearSolution)**：任何几何切除、域收缩或网格拓扑更新后，必须显式调用 `model.sol('sol1').clearSolution`（严禁对 `model.study('std1')` 调用不存在的 `clearSolution`），彻底抹除旧坐标方程残留。
10. **常驻复用与单次求解**：严禁频繁冷启动 MATLAB 进程探查碎片属性；模型修改与解耦过程严禁在中间反复调用求解器，必须全部配置完毕后只执行唯一一次 `runAll`。
11. **几何替换四层显式重锚定**：物理删除旧几何并新建 `Polygon` 后，必须严格执行四层重锚定：(1) 材料 `model.material('pmat2').selection.set([1])`；(2) 父物理场与二级反应 `reac1`/`porous1` 设为 `[1]`；(3) 三级 LTNE 传热子特征 `ht.porous1.fluid1.*` 与 `ht.porous1.pm1.*` 逐一重绑边界/域；(4) 映射网格 `mesh1.feature('map1').selection.set([1])` 并停用 `edg1, copy1`。
12. **边界特征严对语义字典**：达西与各物理场进出口特征必须严格依照母本探查结果核准激活状态（如 `dl.out2` 激活并设 `p0=0`、`dl.out1` 停用），杜绝同名特征混淆。
13. **无头数据提取双重核验**：求解完成后同时校验 `length(model.sol('sol1').getU)`（确认 `DOFs > 100,000`）与 `mpheval` 物理场极值分布（气固温度、焦炭转化率、氧气浓度、床层压降、轴向变截面固相流速），确保物理与数值双重自洽。
