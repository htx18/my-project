---
name: petrosim-com-automation
description: >-
  Single source of truth for controlling Petro-SIM 7.6 via Python pywin32 COM Automation in headless/remote-VM workflows. Covers COM TypeInfo introspection, empty-stream molar/mass initialization, single-cell UNIQUAC BIP editing (Aij.Variables), 3-phase extractive distillation column (C-0601) DOF & stepped warm-start convergence, unattended calibration guardrails, and troubleshooting.
---
# AI 驱动 Python COM 操控 Petro-SIM 流程模拟、单塔收敛与 BIP 标定全栈指南 (Single Source of Truth)

> **核心定位**：本文档是 Agent 通过 Windows COM Automation（零 Computer Use / 零视觉点击）接管 Petro-SIM 7.6 流程模拟与参数标定任务的**唯一知识底座**，重点解决三大问题：
> 1. **适应专网远程虚拟机约束**：所有脚本单文件自包含、零第三方依赖（仅 Python 标准库 + `pywin32`）、逐行实时落盘日志，把跨机文件搬运次数压缩到最低；
> 2. **固化 Petro-SIM COM 底层契约**：明确单位制换算、`-32767.0` 空值哨兵、空流股摩尔分率先行初始化、以及 **UNIQUAC `Aij` 单格 `Dispatch(Variables[i][j])` 毫秒级写入** 等实战铁律；
> 3. **正向四阶段流水线**：确立“COM TypeInfo 与流股/自由度全量探查 $\to$ 单塔阶梯预热收敛 $\to$ 冻结求解器改写 BIP 与自动标定 $\to$ 物理边界核验”的标准作业流程。

---

## 一、 远程虚拟机运行与文件组织规范 (Remote-VM SOP)

1. **零第三方依赖**：远程专用网虚拟机通常断网且仅装有基础 Python + `pywin32`，所有脚本严禁依赖 `optuna` / `scipy` / `pandas`，仅使用 Python 标准库（`os, csv, json, math, random, time, traceback`）+ `win32com.client`。
2. **文件命名辨识度原则**：所有脚本和输出报告**必须在文件名开头用序号与功能前缀区分**（如 `01_inspect_...`、`02_calib_...`），禁止仅靠末尾数字区分。
3. **实时落盘防丢日志**：脚本启动第 1 行立即创建报告文件，每条日志调用 `print(..., flush=True)` 并同步追加写入磁盘；严禁攒到 `main()` 末尾才写文件。
4. **参数跑前先打印**：任何批量寻优/扫参循环，必须在调用求解器**之前**先打印并落盘当前尝试的参数组（`TRYING: ...`），方便一旦卡死直接定位雷区参数。
5. **标准 COM 连接模板（防隐藏窗口挂死与权限报错）**：
   ```python
   import win32com.client

   app = None
   for pid in ["PetroSIM.Application.7.6", "PetroSIM.Application.7", "PetroSIM.Application"]:
       try:
           app = win32com.client.GetActiveObject(pid)
           break
       except Exception:
           pass
   if app is None:
       app = win32com.client.Dispatch("PetroSIM.Application.7.6")
   app.Visible = True  # 必须立刻设为 True，否则后台隐身实例遇弹窗会静默挂死！
   ```
   *注：Petro-SIM 若以管理员权限运行，PowerShell/CMD 也应使用管理员权限，否则 `GetActiveObject` 会报 `(-2147221021, '操作无法使用')`。*

---

## 二、 Petro-SIM COM 底层契约与核心单位制

### 1. 内部默认单位制与哨兵值
通过 COM 读取/写入 `.Value` 时，Petro-SIM 底层强制使用以下内部单位（与界面显示单位无关）：
| 物理量 | COM 内部单位 | 常用工厂单位换算 |
| :--- | :--- | :--- |
| 温度 `Temperature` | `°C` | 直接写入摄氏度 |
| 压力 `Pressure` | `kPa`（绝压） | `MPa(g)` 需转换为 `P_kPa = P_MPag * 1000 + 101.325` |
| 质量流量 `MassFlow` | `kg/s` | `t/h` 除以 `3.6`；`kg/h` 除以 `3600.0` |
| 摩尔流量 `MolarFlow` | `kgmole/s` | 塔默认 `Reflux Rate` 等 Spec 往往是摩尔流量，切勿误填质量流量 |
| 空值 / 未计算哨兵 | `-32767.0` | 任何物理量 `< -30000` 均表示 `<empty>` / 未收敛 |

### 2. 空流股组分写入铁律（防 `Unknown Compositions` 不闪蒸）
对从全流程裁剪后变为空白（`Composition = <empty>`）的流股，**只调用 `ComponentMassFraction.SetValues(vec, "")` 不会触发内部摩尔基转换，导致 `MolarFlow / Enthalpy / VF` 始终停留在 `-32767.0`**。
正确写法必须先初始化 `ComponentMolarFraction`，再写 `ComponentMassFraction`：
```python
def set_stream_mass_fracs(stream, comp_names, frac_dict):
    vec = [0.0] * len(comp_names)
    name_to_idx = {n: i for i, n in enumerate(comp_names)}
    for cname, val in frac_dict.items():
        vec[name_to_idx[cname]] = float(val)
    total = sum(vec)
    vec = tuple(v / total for v in vec)
    try:
        cur_mol = stream.ComponentMolarFractionValue
        if not cur_mol or sum(float(x) for x in cur_mol if x and float(x) > 0) < 0.5:
            stream.ComponentMolarFraction.SetValues(vec, "")
    except Exception:
        pass
    stream.ComponentMassFraction.SetValues(vec, "")
```

### 3. UNIQUAC 二元交互参数（`Aij / Bij`）写入铁律
* **严禁整表写入**：`pp.AijValue = mat` 或 `pp.Aij.SetValues(mat, "")` 会覆盖 `100×100` 对角线（`CanModify == False`），必报权限拒绝 `-2147024891` 或导致 COM 挂起；
* **严禁在 `Solver.CanSolve == True` 时改写 BIP**：会触发同步全流程重算导致界面和 COM 假死；
* **严禁调用 `StartBasisChange()`**：在 Petro-SIM 7.6 COM 接口中，哪怕 `CanSolve = False`，先调 `StartBasisChange()` 再写 `pp.Aij.Variables` 也会触发 COM/UI 死锁卡死！
* **锁死 Spec 时必须用 Spec 轻推两步重算（`col_fs.Reset()` 单独使用可能不触发重算）**：仅修改 `pp.Aij` 不会把已收敛的塔标为“需重算”。在 `12_test_bip_resolve.py` 中之所以 `Step 2` 有变化，是因为前面 `Step 1a/1b` 已经把塔算了一遍；单独依赖 `col_fs.Reset()` 仍可能跳过计算。**实测 100% 必触发重算的写法**是在 `CanSolve=True` 后对某个 Spec（如 `Reflux Ratio`）轻推 `+0.005` 算一遍再恢复原值算一遍（总耗时 ~2s/组）：
  ```python
  case.Solver.CanSolve = False  # 1. 先冻结求解器
  cell = win32com.client.Dispatch(pp.Aij.Variables[i][j])  # 2. 必须包装原始 PyIDispatch！
  cell.Value = float(new_val)   # 3. 直接修改单个非对角线元素（严禁调 StartBasisChange）
  sp_rr.Goal.Value = FIXED_RR + 0.005
  case.Solver.CanSolve = True   # 4. 恢复求解器并轻推 Spec 强制重算
  col_fs.Run()
  wait_solver_idle_with_abort(case, 8.0)
  sp_rr.Goal.Value = FIXED_RR   # 5. 恢复真实 Spec 值再收敛一次
  col_fs.Run()
  ```

---

## 三、 四阶段标准化建模与标定流水线 (4-Stage Pipeline)

### Stage 1：一次性全量探查（含 COM TypeInfo 与塔完整解剖）
接手任何 `.ksc` 模型时，第一步必须运行单次探查脚本，同时拉取以下 5 类信息（缺一不可）：
1. **热力学底座**：所有 `FluidPackage` 名称、物性方法（如 `UNIQUAC - PR`）、组分清单、以及关键组分对的 `Aij / Bij` 缺失项（检查是否有 `-32767.0`）；
2. **流程树与流股全属性**：外层流程与塔内子流程中所有流股的 `T / P / MassFlow / MolarFlow / MolarEnthalpy / VF / FluidPackage / NonZero Comps`；
3. **塔完整静态解剖**：`col_fs.DegreesOfFreedom`、`col.AttachedFeeds`（确认无隐藏断裂进料）、`Main TS` 板数与顶底压力、`Condenser`/`Reboiler` 类型；
4. **Spec 全表**：所有 `Specifications` 的 `Name / IsActive / Goal / CurrentValue / Error`；
5. **未知对象自省**：遇到不确定的 COM 方法名，严禁盲猜，直接调用 `obj._oleobj_.GetTypeInfo()` 打印全部 `METHOD / PROPGET / PROPPUT` 签名。

### Stage 2：最小工段裁剪与单塔收敛（以云南 `C-0601` 为基准范例）
1. **屏蔽冗余模块**：从全流程裁剪出目标工段后，将多余的半塔/残留模块设为 `IsIgnored = True`（如 `C-0601-1`）。
2. **剔除缺失 BIP 的痕量组分**：若进料中某痕量组分与溶剂之间 `Aij == -32767.0`（如加氢后仅 0.5% 的 `C6O_1*` 与 `SULFOLANE`），在单塔标定初期应剔除或先补齐 BIP。
3. **选择物理自洽且收敛域宽的自由度组合**：
   - 三相冷凝器精馏塔（`condenser3op` + `bpreboiler`）有 **3 个自由度**；
   - **禁止同时锁死塔底与塔顶两个产品采出流量**（极易导致微量水相质量不平而无解）；
   - **禁止将下游空冷后温度误设为塔顶冷凝器温度**（例如 `TI06029 = 38.6 °C` 是空冷后温度，而塔顶冷凝器实际为 `~83 °C`）；
   - **推荐收敛 Spec 组合**：`Reflux Ratio`（无量纲）+ `c0601_bott Draw Rate`（`kg/s`）+ `Reboiler Boilup Ratio`（无量纲）。
4. **阶梯预热收敛**：大跨度改动塔底采出量或进料时，切勿一步跳变，应从已收敛基态分步平滑推进（如 `200.0 -> 208.0 -> 215.2 t/h`），不要在求解前反复开关 `col.IsIgnored`。

### Stage 3：防卡死自动标定循环（严格区分“标定”与“优化”）
1. **标定（Calibration）的严格定义**：
   - **唯一目标**：让模型输出尽可能拟合**工业现场真实测量数据**（DCS 实测塔板温度剖面、压降、化验室真实分析值），**严禁把操作规程中的“合格/设计指标”（如抽余油含苯 $\le 1.80\%$）作为惩罚项塞进标定目标函数**。即使现场实际运行产品不合格，标定出的模型也必须如实复现。
   - **变量严格分层**：标定时**必须按 DCS 实测值固定已知的操作变量与边界条件**（如进料流量/温度、已知采出流量、回流比），**只调节本征物理/热力学参数**（如 UNIQUAC 二元交互参数 `Aij / Aji`、塔板效率）；严禁把操作变量和热力学参数混在一起调，避免将标定做成“工艺寻优”。
   - **多工况联合拟合**：单日工况容易产生参数补偿效应，正式标定应使用多组不同日期/负荷的实测工况联合回归同一套本征 BIP。
2. **限制单次迭代上限与超时强停**：
   - 启动时设置 `col6_fs.MaximumIterations = 50`，防止奇异参数组无限迭代；
   - 求解等待超过 `10 s` 自动执行 `case.Solver.CanSolve = False` 强行中止。
3. **安全信任域与自动回血**：
   - UNIQUAC `Aij` 全局探索步幅控制在 `±20%` 以内（局部精修 `±8%`），避免 `±50%` 巨幅跳变引发奇异矩阵；
   - 一旦某轮发散或超时，立即恢复当前最优 BIP 并执行一次阶梯预热，防止坏初值污染后续所有轮次。
4. **异常输出过滤**：读取出口组分时必须检查 `val >= 0`（过滤未刷新导致的 `-32767` 异常值）。

### Stage 4：物理机理对账与边界诊断
标定完成后，若 `RMSE_T`（单位：**°C**，而非百分比）停滞在平台期，切勿盲目增加迭代轮次，应优先排查三项物理边界：
1. **溶剂含水率与塔底泡点**：检查 `wate to c0604` 实际脱水量；若过量水（如 `3.25%`）滞留塔底，会显著拉低塔底温度 `T76` 并顶高中段温度；
2. **高占比非芳组分的 BIP 覆盖度**：不能只调 `nC6_1*`，需同步覆盖 `2MP_1*`、`3MP_1*`、`MCP_1*` 等主组分；
3. **进料真实化验组成**：确认哪些组分比例来源于化验室实测、哪些属于人工估算，避免将进料误差转嫁给 BIP。

---

## 四、 常见 Petro-SIM COM 踩坑速查表 (Troubleshooting Lookup)

| 报错信息或异常现象 | 真实底层根因 | 标准修复动作 |
| :--- | :--- | :--- |
| **`(-2147221021, '操作无法使用')`** | `GetActiveObject` 遇 UAC 权限不匹配（Petro-SIM 为管理员而终端非管理员）或无活跃实例 | 用管理员权限开终端，并在代码中保留 `GetActiveObject` $\to$ `Dispatch` 回退 |
| **程序卡死且未唤起 Petro-SIM 窗口** | `Dispatch` 启动了隐身后台进程（`Visible=False`）并卡在隐藏启动/版本提示弹窗 | 连接后第一行强制 `app.Visible = True` |
| **`Feed Properties Invalid` / `does not have enough information`** | 空流股只写了 `ComponentMassFraction` 未初始化摩尔分率，导致 `MolarFlow / VF = -32767` | 先写 `ComponentMolarFraction.SetValues(vec, "")`，再写 `ComponentMassFraction.SetValues(vec, "")` |
| **`(-2147024891)` 访问被拒绝（写 `Aij` 时）** | 试图整表写入 `100×100` 矩阵，撞到对角线 `CanModify == False` | 改为单格修改 `Dispatch(pp.Aij.Variables[i][j]).Value` |
| **`TypeError: PyIDispatch has read-only attributes`** | `pp.Aij.Variables[i][j]` 返回的是未包装的原始 `PyIDispatch` 指针 | 先用 `win32com.client.Dispatch(...)` 包装再赋值 `.Value` |
| **写单格 `cell.Value` 时软件停滞卡死** | `case.Solver.CanSolve` 仍为 `True`，改 BIP 触发全流程同步重算 | 改 BIP 前必须先设 `case.Solver.CanSolve = False`，全部改完再恢复 `True` |
| **打印 `pp.Aij.CanModify` 终端刷爆一万个 `True`** | `CanModify` 是 `100×100` 布尔矩阵而非单个布尔值 | 仅索引打印目标单元格 `pp.Aij.CanModify[i][j]` |
| **塔求解瞬间返回 `Error = -32767.0`（零迭代）** | 自由度不为 0、摩尔流量单位填错（如 `Reflux Rate` 误填质量流量）、或水相质量不平 | 核对 `DegreesOfFreedom == 0`，改用 `Reflux Ratio` + 单采出流量 + `Boilup Ratio` |
| **标定中途某轮发散后，后面几十轮全失败** | 坏参数组留下发散初值，后续轮次直接从坏初值继续迭代 | 设置 `MaximumIterations = 50` + 超时中止 + 失败后自动恢复最优参数并阶梯预热 |

---

## 五、 零弯路硬性准则 12 条

1. **零第三方依赖**：远程虚拟机脚本只用 Python 标准库 + `pywin32`。
2. **前缀高辨识命名**：脚本与报告均以序号/功能前缀开头，方便快速区分版本。
3. **实时流式落盘**：第 1 行即建日志文件，每步即时追加 `flush`，跑参数前先打印 `TRYING`。
4. **先探后改，用 TypeInfo 杜绝盲猜**：陌生 COM 对象直接用 `_oleobj_.GetTypeInfo()` 导出签名。
5. **必须显式 `app.Visible = True`**：禁止在隐身模式下盲跑可能弹窗的 Petro-SIM 实例。
6. **空流股必先初始化摩尔分率**：写入后必须回读 `VF >= 0` 和 `MolarFlow > 0` 确认闪蒸成功。
7. **改 BIP 必先冻结求解器**：`Solver.CanSolve = False` $\to$ `Dispatch(Aij.Variables[i][j]).Value = v` $\to$ 恢复 `True`。
8. **严禁整表覆写 `Aij`**：永远只改非对角线目标组分对的单格对象，不碰只读对角线。
9. **核对内部单位制**：`MassFlow` 用 `kg/s`，`Pressure` 用 `kPa` 绝压，`Reflux Rate` 警惕摩尔单位陷阱。
10. **三相塔守住水相质量平衡**：切勿同时锁死所有出料流量，切勿把下游空冷温度错当冷凝器温度。
11. **大跨度调参必用阶梯预热**：从已收敛绿态分步推向目标工况，避免一步跳变踩进奇异区。
12. **标定必带迭代上限与发散回血**：`MaximumIterations = 50` + 超时强停 + 失败自动还原，过滤 `-32767` 异常读数。
