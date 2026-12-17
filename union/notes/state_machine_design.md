# 滴滴即时物流任务状态机设计方案 (单领域事实源架构)

> **设计背景**：依据飞书文档《滴滴无人车远遥操作流程》及《滴滴项目业务平台需求》（含 1106 最新路测优化项），重点解决**车端未自主靠边导致滴滴回调早退**以及**任务取消后路中停车缺乏靠边闭环**两大业务痛点。

---

## 一、 架构原则：单事实源 (Single Source of Truth) + 协议适配器

在分析业务本质后，系统采用**“单领域事实源 + 无状态网关适配”**的最佳架构设计，彻底杜绝分布式双状态机带来的状态冗余、时序撕裂与网络竞态问题。

```mermaid
flowchart TD
    subgraph DidiPlatform ["滴滴出行 / 开放平台"]
        DidiAPI["滴滴 API / 回调接口 (Started / Finished / Canceled)"]
    end

    subgraph DidiServer ["didi-server (轻量协议网关适配层)"]
        DidiAdapter["订单映射与三阶段回调通道
        (PENDING -> ACCEPTED -> RUNNING -> COMPLETED / CANCELED)
        - 保持轻量纯粹，不维护物理世界执行细节
        - 仅订阅或对账 xz-server 的最终履约交付与取消"]
    end

    subgraph XzServer ["xz-server (唯一领域模型 & 状态事实源)"]
        XzFSM["即时任务生命周期状态机
        CREATED -> EXECUTING -> PENDING_PARK -> FINISHED
                            └─> CANCELING_PARK -> CANCELED"]
        WorkOrderEngine["工单与远遥调度引擎
        (派发/关闭终点靠边工单、取消靠边工单、U3D强提示)"]
    end

    subgraph EdgeClients ["端侧协同"]
        Vehicle["车端底盘 / 智驾 (C4/NOA)"]
        U3D["U3D 远遥端 (人工接管挪车、对齐朝向、点击视同到达)"]
    end

    DidiAPI <--> DidiServer
    DidiServer <--> XzServer
    XzServer <--> Vehicle
    XzServer <--> U3D
    Vehicle <--> U3D
```

### 职责分工原则：
1. **`xz-server` 拥有唯一的任务生命周期真实状态**：
   - 所有的物理过程（车端自驾、路口到达、是否靠边、远遥接管、工单派发与人工确认）全部在 `xz-server` 内聚收敛；
   - **核心定义**：只有在车辆真正停在道路最右侧并人工确认后，任务才算达到 **`FINISHED`（履约交付完成）** 或 **`CANCELED`（取消安全靠边）**。
2. **`didi-server` 免受底层技术局限的污染**：
   - “车端能不能自动靠边”、“远遥是否需要挪车”是自动驾驶系统的技术局限与运营落地手段，不属于滴滴履约的业务范畴；
   - `didi-server` 不需要引入复杂的物理中间态，只要 `xz-server` 处于靠边阶段，didi-server 就认定车辆处于“在途行驶（RUNNING）”，**天然免疫回调早退**。
   - 当未来车端支持“自主靠边”算法时，仅需在 `xz-server` 内部简化流转，`didi-server` 代码**零变更**。

---

## 二、 xz-server 领域状态机详细设计 (核心事实源)

### 1. 状态转移图

```mermaid
stateDiagram-v2
    [*] --> CREATED: didi-server 下单创建任务 (POST /immediate-tasks)
    
    CREATED --> EXECUTING: 发车 (激活 NOA 或 确认发车)

    state EXECUTING {
        [*] --> AutoNav: 自驾 NOA 行驶中
        AutoNav --> RemoteTakeover: 远遥接管行驶 (Link点/途中接管)
        RemoteTakeover --> AutoNav: 切回自驾模式
    }

    %% 到达终点分支 (Case 3/4 自驾终点)
    EXECUTING --> PENDING_PARK: 车端接近/上报到达终点 (ProximityArrival / EndAligned=true)
    
    state PENDING_PARK {
        [*] --> CreateParkOrder: 自动生成并派发【终点靠边工单】
        CreateParkOrder --> PushU3DPrompt: U3D 弹出强提示【请遥控车辆完成靠边，并确认到达！】+ 终点期望朝向
        PushU3DPrompt --> ManualParking: 远遥人员人工接管挪车至道路最右侧
    }

    %% 靠边验收完成
    PENDING_PARK --> FINISHED: 远遥人员在任务卡点击【视同到达】(deem-arrival)

    %% Case 1/2/5 末端一步送达分支
    EXECUTING --> FINISHED: 远遥末端直接遥控靠边后点击【视同到达】(不弹靠边工单)

    %% 取消任务分支 (在途中任意时刻收到取消)
    EXECUTING --> CANCELING_PARK: 收到取消请求 (滴滴发起 / 后台发起)
    
    state CANCELING_PARK {
        [*] --> CreateCancelOrder: 自动生成并派发【取消接管靠边工单】
        CreateCancelOrder --> PushCancelPrompt: U3D 弹出常驻强提示【任务已被取消，请遥控车辆靠边！】(取消10s消失逻辑)
        PushCancelPrompt --> ManualCancelParking: 远遥人员遥控车辆停靠道路最右侧停稳
    }

    %% 取消靠边验收完成
    CANCELING_PARK --> CANCELED: 远遥人员在任务卡点击【完成靠边停车】

    FINISHED --> [*]: 运力释放，通知下游已完成
    CANCELED --> [*]: 运力释放，通知下游已取消
```

### 2. 状态、动作与工单联动矩阵

| xz-server 任务状态 | 车辆当前物理场景 | 关联工单与系统动作 | U3D 强提示文案与消除规则 | 状态推进驱动者 |
| :--- | :--- | :--- | :--- | :--- |
| `CREATED` | 待发车阶段 | Case 1/3: 起点遥控工单<br>Case 2/4: 新任务工单 | Case 1/3: `【滴滴任务】请将车辆遥控到Link点附近！`<br>Case 2/4: `【滴滴任务】请观察车辆周围环境并确认发车！` | 车辆切入 NOA 或操作员确认发车 |
| `EXECUTING` | 在途行驶中 | Link点遥控工单（若需）或异常接管工单 | Case 1/2 Link点: `【滴滴任务】请将车辆从Link点遥控到终点！` | 车辆到达终点或收到取消 |
| **`PENDING_PARK`** | **车端自驾到达终点（停在路中）** | **自动创建【终点靠边工单】** | **`【滴滴任务】请遥控车辆完成靠边，并确认到达！`**<br>*(地图绘制终点切线朝向角度，消除：点击视同到达)* | **车端接近终点自动触发拦截** |
| **`CANCELING_PARK`** | **任务中途取消（车在路中缓停）** | **自动创建【取消接管靠边工单】** | **`【滴滴任务】任务已被取消，请遥控车辆靠边！`**<br>*(红色底块强提示，取消原 10s 消除规则)* | **接收到滴滴/小竹后台取消指令** |
| **`FINISHED`** | **车辆已安全靠边并对齐车头** | **靠边工单自动关闭** | 提示消除，任务卡转入完成态 | **远遥人员点击【视同到达】** |
| **`CANCELED`** | **车辆已安全靠边停稳** | **取消工单自动关闭** | 提示消除，车辆运力释放为可调度 | **远遥人员点击【完成靠边停车】** |

---

## 三、 didi-server 轻量协议网关映射机制

因为 `xz-server` 严格把守住了 `FINISHED` 与 `CANCELED` 的进入门槛，`didi-server` 保持极简设计：

### 1. didi-server 状态映射规则

```
┌───────────────────────────────┐           ┌────────────────────────────────┐
│   xz-server 内部任务状态        │           │    didi-server 对外映射状态     │
├───────────────────────────────┤           ├────────────────────────────────┤
│ CREATED                       │ ───────>  │ ACCEPTED                       │
│ EXECUTING (自驾中/遥控中)       │ ───────>  │ RUNNING (在途执行中)            │
│ PENDING_PARK (终点待靠边)      │ ───────>  │ RUNNING (在途执行中 - 绝不早退!) │
│ CANCELING_PARK (取消待靠边)    │ ───────>  │ CANCELING (取消处理中)          │
│ FINISHED (靠边验收完成)        │ ───────>  │ COMPLETED (触发滴滴 Finished 3)│
│ CANCELED (取消靠边停稳)        │ ───────>  │ CANCELED (触发滴滴 Canceled 4) │
└───────────────────────────────┘           └────────────────────────────────┘
```

### 2. didi-server 对账器 (`VehicleMissionReconciler`) 行为保证
- **零改动/极小改动**：对账器轮询 xz-server 时，只要任务处于 `PENDING_PARK`（待靠边），映射为在途，**绝对不推进到 `COMPLETED`，自然拦截滴滴回调**；
- 只有查询到 xz-server 返回终态 `FINISHED` 时，对账器才推进到 `COMPLETED` 并发送滴滴 `Finished(3)` 回调；
- 只有查询到 xz-server 返回终态 `CANCELED` 时，对账器才推进到 `CANCELED` 并发送滴滴 `Canceled(4)` 回调。

---

## 四、 跨系统完整时序交互图（以 Case 4 自驾直达为例）

```mermaid
sequenceDiagram
    autonumber
    actor Driver as 远遥操作员 (U3D)
    participant Vehicle as 车端 (C4/底盘)
    participant XZ as xz-server (唯一事实源)
    participant DidiSvc as didi-server (网关)
    participant Didi as 滴滴开放平台

    Note over Vehicle, Didi: 车辆处于自驾中 (xz: EXECUTING / didi: RUNNING)

    Vehicle->>XZ: 1. 车辆到达终点 (ProximityArrival / EndAligned=true)
    Note over XZ: 识别为滴滴即时物流任务，严格拦截 FinishTask 自动完结
    XZ->>XZ: 2. 状态流转 -> PENDING_PARK
    XZ->>XZ: 3. 自动生成【终点靠边工单】
    XZ->>Driver: 4. 推送强提示【请遥控车辆完成靠边，并确认到达！】+ 标出 EndHeading 朝向
    
    loop 周期对账巡检
        DidiSvc->>XZ: 5. GET /immediate-tasks/one 查询任务状态
        XZ-->>DidiSvc: 6. 返回 state = PENDING_PARK
        Note over DidiSvc: didi-server 保持 RUNNING，绝不触发滴滴 Finished 回调！
    end

    Driver->>Vehicle: 7. 远遥接管：手动将车辆摇至道路最右侧停稳，校准车头朝向
    Driver->>XZ: 8. 任务卡点击【视同到达】(/deem-arrival)
    XZ->>XZ: 9. 关闭【终点靠边工单】，消除 U3D 提示
    XZ->>Vehicle: 10. 同步车端 C4 到站收敛
    XZ->>XZ: 11. 执行 FinishTask，状态流转 -> FINISHED

    DidiSvc->>XZ: 12. GET /immediate-tasks/one 查到任务状态变更为 FINISHED
    DidiSvc->>DidiSvc: 13. 推进状态 -> COMPLETED
    DidiSvc->>Didi: 14. 触发滴滴完结回调 Finished(3)
    Note over Didi, DidiSvc: 滴滴订单合规完结，现场安全停靠无违章
```

---

## 五、 落地实施分阶段演进计划

### 阶段一：`xz-server` 任务到达与取消拦截改造（核心根基）
1. **状态定义**：在 xz-server 的 `ImmediateLogisticsTask` 状态流转中引入 `PENDING_PARK` 和 `CANCELING_PARK`。
2. **到站拦截**：修改 `ImmediateTaskService.ProximityArrival`，当 `EndAligned == true` 时，拦截直接调用 `FinishTask`，改为转入 `PENDING_PARK`。
3. **取消拦截**：修改 `ImmediateTaskService.CancelTask`，取消时不直接置为 `CANCELED`，转入 `CANCELING_PARK`。
4. **人工确认驱动完结**：
   - 现有的 `InternalDeemArrival`（视同到达）作为触发 `PENDING_PARK -> FINISHED` 的唯一收敛入口；
   - 新增/复用取消确认接口，作为触发 `CANCELING_PARK -> CANCELED` 的收敛入口。

### 阶段二：工单系统与 U3D 客户端联动
1. **工单创建与关闭**：
   - 任务进入 `PENDING_PARK` 时自动创建【终点靠边工单】；视同到达后自动关闭。
   - 任务进入 `CANCELING_PARK` 时自动创建【取消接管靠边工单】；完成靠边后自动关闭。
2. **U3D 交互对齐**：
   - 弹出指定文案的常驻强提示；
   - 地图透传 `EndHeading` 高亮绘制目标车头朝向。

### 阶段三：`didi-server` 对账防线校验
1. 校验 `didi-server` 查询 xz-server 任务详情的逻辑，确保将 `PENDING_PARK` 视为在途，不触发 Finished；
2. 增加超时兜底监控：当车辆停留在待靠边状态超过阈值（如 5-10 分钟）未确认时，向告警群推送异常超时，防止滴滴超时处罚。
