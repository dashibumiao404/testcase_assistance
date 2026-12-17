# 滴滴即时物流任务全场景状态机与路测优化设计方案

> **文档定位**：依据飞书文档《滴滴无人车远遥操作流程》及《滴滴项目业务平台需求》（含 1106 最新路测优化项），结合当前 `xz-server` 与 `didi-server` 代码底座，专门针对**Case 1~Case 5 任务状态流转**、**终点靠边拦截（防早退）**与**取消接管靠边闭环**编写的专项方案。

---

## 一、 核心痛点与现有状态机资产梳理

### 1. 现有资产认知（无需推翻，全面复用）
通过代码核验发现，`xz-server` 原本就已经设计了针对脱网接驳的精细状态：
- **`REMOTE_FIRST_MILE`（首公里遥控接驳）**：用于起点不在腾讯地图时，远遥人员从起点摇车至 Link 点（对应 Case 1、Case 3）。
- **`AUTONAV_GOING`（干线自主驾驶中）**：车辆在腾讯地图路网上开启 NOA 自主巡航行驶。
- **`REMOTE_LAST_MILE`（末公里遥控送达）**：用于终点不在腾讯地图（`EndAligned == false`）时，车辆自驾至终点 Link 点后，由远遥人员接管摇车至终点（对应 Case 1、Case 2）。

### 2. 核心漏洞定位
飞书文档指出的**“车端未靠边导致滴滴回调早退”**问题，其根因高度聚焦：
- 在 `ImmediateTaskService.ProximityArrival`（接近终点判定）中：
  - 当 `EndAligned == false` 时，系统会正确流转至 `REMOTE_LAST_MILE` 由远遥接管；
  - 但当 **`EndAligned == true`（Case 3 / Case 4 终点在网直达）** 时，现有代码直接调用了 `s.FinishTask(..., TaskStopArrivalMethodAuto)`。
  - 这一步直接将任务推向 `FINISHED` 终态，导致车辆停在主干道中间，而 `didi-server` 已提前向滴滴上报完成，发生严重早退违章。

---

## 二、 五种任务场景全流程状态机映射矩阵

依据飞书文档规范，五种任务场景在系统中的完整状态流转如下：

| 任务场景 (Case) | 起点 / 终点地图情况 | xz-server 任务状态机完整流转路径 | 终点靠边与工单规则 | U3D 远遥端核心工作项与提示 | didi-server 视角 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Case 1** | 起点脱网<br>终点脱网 | `CREATED` $\rightarrow$ `REMOTE_FIRST_MILE` $\rightarrow$ `AUTONAV_GOING` $\rightarrow$ `REMOTE_LAST_MILE` $\rightarrow$ `FINISHED` | **不弹靠边工单**<br>末端遥控直接靠边 | ① 收到起点工单，遥控至 Link 点确认发车；<br>② 收到 Link 点工单，遥控至终点直接靠边，点【视同到达】完结。 | `ACCEPTED` $\rightarrow$ `RUNNING` $\rightarrow$ `COMPLETED` |
| **Case 2** | 起点在网<br>终点脱网 | `CREATED` $\rightarrow$ `AUTONAV_GOING` $\rightarrow$ `REMOTE_LAST_MILE` $\rightarrow$ `FINISHED` | **不弹靠边工单**<br>末端遥控直接靠边 | ① 收到新任务工单，确认发车进 NOA；<br>② 收到 Link 点工单，遥控至终点直接靠边，点【视同到达】完结。 | `ACCEPTED` $\rightarrow$ `RUNNING` $\rightarrow$ `COMPLETED` |
| **Case 3** | 起点脱网<br>终点在网 | `CREATED` $\rightarrow$ `REMOTE_FIRST_MILE` $\rightarrow$ `AUTONAV_GOING` $\rightarrow$ **`PENDING_PARK`** $\rightarrow$ `FINISHED` | **【重点拦截】弹出靠边工单**<br>自驾停路中，需挪车 | ① 收到起点工单，遥控至 Link 点确认发车；<br>② **自驾到终点后拦截自动完结，生成靠边工单**；遥控靠边校准车头，点【视同到达】完结。 | `ACCEPTED` $\rightarrow$ `RUNNING` (拦截回调) $\rightarrow$ `COMPLETED` |
| **Case 4** | 起点在网<br>终点在网 | `CREATED` $\rightarrow$ `AUTONAV_GOING` $\rightarrow$ **`PENDING_PARK`** $\rightarrow$ `FINISHED` | **【重点拦截】弹出靠边工单**<br>自驾停路中，需挪车 | ① 收到新任务工单，确认发车进 NOA；<br>② **自驾到终点后拦截自动完结，生成靠边工单**；遥控靠边校准车头，点【视同到达】完结。 | `ACCEPTED` $\rightarrow$ `RUNNING` (拦截回调) $\rightarrow$ `COMPLETED` |
| **Case 5** | 全程脱网<br>($\le 1000$m) | `CREATED` $\rightarrow$ `REMOTE_FIRST_MILE` (或全程遥控态) $\rightarrow$ `FINISHED` | **不弹靠边工单**<br>全程遥控直接靠边 | ① 收到全程遥控工单，全程人工遥控至终点直接靠边；<br>② 点【视同到达】完结。 | `ACCEPTED` $\rightarrow$ `RUNNING` $\rightarrow$ `COMPLETED` |

---

## 三、 详细技术改造方案

### 1. 架构总览：单事实源 + 轻量网关映射

```mermaid
flowchart TD
    subgraph DidiServer ["didi-server (轻量协议网关)"]
        DidiStatus["仅映射关键状态:
        CREATED/PLANNING -> ACCEPTED
        AUTONAV / REMOTE_* / PENDING_PARK -> RUNNING (防早退!)
        FINISHED -> COMPLETED (触发 Finished 3 回调)
        CANCELED -> CANCELED (触发 Canceled 4 回调)"]
    end

    subgraph XzServer ["xz-server (唯一业务领域实体与状态机)"]
        StateEngine["即时任务状态机:
        - REMOTE_FIRST_MILE (首公里接驳)
        - AUTONAV_GOING (自主巡航)
        - REMOTE_LAST_MILE (末公里遥控)
        - PENDING_PARK (终点待靠边 / 核心新增拦截)
        - CANCELING_PARK (取消待靠边 / 核心新增拦截)
        - FINISHED / CANCELED (人工确认后终态)"]
        WorkOrder["工单与提示引擎 (自动创建/关闭靠边工单、推送常驻强提示)"]
    end

    DidiServer <-->|GET /immediate-tasks/one| XzServer
```

---

### 2. `xz-server` 具体改造逻辑（核心实施点）

#### 改造点 A：终点自驾到达拦截（针对 Case 3 / Case 4）
- **代码位置**：`ImmediateTaskService.ProximityArrival`
- **改造前**：
  ```go
  // EndAligned == true 时直接结单
  if task.EndAligned {
      err := s.FinishTask(ctx, task.VehicleID, task.ID, model.TaskStopArrivalMethodAuto)
      return true, nil
  }
  ```
- **改造后**：
  ```go
  if task.EndAligned {
      // 1. 拦截直接 FinishTask，进入 PENDING_PARK 状态
      err := s.TransitionToPendingPark(ctx, task.VehicleID, task.ID)
      if err != nil {
          return false, err
      }
      // 2. 自动派发【终点靠边工单】(EVT_PARK_<毫秒>_<车辆ID>)
      // 3. 向 U3D 客户端推送强提示：
      //    【滴滴任务】请遥控车辆完成靠边，并确认到达！
      // 4. 地图透传 EndHeading（终点期望朝向角），高亮标注目标停靠角度
      return true, nil
  }
  ```
- **完结驱动**：
  远遥操作员完成靠边停稳后，在任务卡点击【视同到达】，触发 `POST /vehicles/:vehicleID/task-stops/:taskStopID/deem-arrival`，此接口关闭工单、消除提示，并最终调用 `FinishTask` 置为 `FINISHED`。

#### 改造点 B：任务取消靠边闭环
- **代码位置**：`ImmediateTaskService.CancelTask`
- **改造后逻辑**：
  1. 收到滴滴侧取消或平台取消后，向车端下发取消，任务状态置为 **`CANCELING_PARK`**（而不是直接落盘为 `CANCELED` 释放运力）；
  2. 自动派发**【取消接管靠边工单】**；
  3. U3D 弹出常驻红色强提示：`【滴滴任务】任务已被取消，请遥控车辆靠边！`（**彻底移除 10 秒自动消失逻辑**）；
  4. 远遥人员将车辆遥控至最右侧停稳后，点击任务卡【完成靠边停车】按钮；
  5. 接口关闭取消工单，状态正式流转为 **`CANCELED`**，释放车辆运力。

---

### 3. `didi-server` 适配机制（轻量无侵入）

`didi-server` 的对账器 `VehicleMissionReconciler` 天然契合本方案：
- 在 `internal/biz/didi/vehicle_mission_reconciler.go` 的 `mapChassisStateToEvent` 中：
  ```go
  func mapChassisStateToEvent(state string) (enum.VehicleMissionEvent, bool) {
      switch state {
      case "CREATED", "PLANNING":
          return enum.VehicleMissionEventDownstreamAccepted, true
      case "AUTONAV_GOING", "REMOTE_FIRST_MILE", "REMOTE_LAST_MILE", "PENDING_PARK":
          // 【核心保障】：PENDING_PARK 映射为在途中 Started，保持 RUNNING，绝不触发 Finished(3) 回调！
          return enum.VehicleMissionEventDownstreamStarted, true
      case "CANCELING_PARK":
          return enum.VehicleMissionEventCancelRequested, true
      case "FINISHED":
          // 仅在人工靠边确认后触发完结回调
          return enum.VehicleMissionEventDownstreamCompleted, true
      case "CANCELED":
          // 仅在人工靠边确认后触发取消回调
          return enum.VehicleMissionEventDownstreamCanceled, true
      case "FAILED":
          return enum.VehicleMissionEventDownstreamFailed, true
      default:
          return "", false
      }
  }
  ```

---

## 四、 跨系统端到端时序图（以 Case 4 自驾直达为例）

```mermaid
sequenceDiagram
    autonumber
    actor Driver as 远遥操作员 (U3D)
    participant Vehicle as 车端底盘 (C4/NOA)
    participant XZ as xz-server (唯一事实源)
    participant DidiSvc as didi-server (网关)
    participant Didi as 滴滴开放平台

    Note over Vehicle, Didi: 车辆自驾中 (xz: AUTONAV_GOING / didi: RUNNING)

    Vehicle->>XZ: 1. 车辆到达终点 (ProximityArrival 且 EndAligned=true)
    Note over XZ: 拦截自动完结，不调用 FinishTask
    XZ->>XZ: 2. 状态流转 -> PENDING_PARK
    XZ->>XZ: 3. 自动生成【终点靠边工单】
    XZ->>Driver: 4. 推送强提示【请遥控车辆完成靠边，并确认到达！】+ 标出期望朝向
    
    loop 周期轮询对账
        DidiSvc->>XZ: 5. GET /immediate-tasks/one 查询状态
        XZ-->>DidiSvc: 6. 返回 state = PENDING_PARK
        Note over DidiSvc: didi-server 维持 RUNNING，坚决拦截 Finished 回调！
    end

    Driver->>Vehicle: 7. 远遥接管：手动将车辆摇至最右侧停稳，校准车头朝向
    Driver->>XZ: 8. 任务卡点击【视同到达】(/deem-arrival)
    XZ->>XZ: 9. 关闭【终点靠边工单】，提示消除
    XZ->>Vehicle: 10. 同步车端 C4 到站收敛
    XZ->>XZ: 11. 执行 FinishTask，状态流转 -> FINISHED

    DidiSvc->>XZ: 12. 轮询查到状态变更为 FINISHED
    DidiSvc->>DidiSvc: 13. 本地推进 -> COMPLETED
    DidiSvc->>Didi: 14. 触发滴滴完结回调 Finished(3)
    Note over Didi, DidiSvc: 滴滴订单合规完结，现场安全停靠无违章
```

---

## 五、 方案核心优势总结

1. **零冗余、低风险**：
   - 充分复用了原有的 `REMOTE_FIRST_MILE`、`AUTONAV_GOING` 和 `REMOTE_LAST_MILE` 状态，逻辑契合度 100%；
   - 仅仅修补了“终点自驾到达时错误直调 FinishTask”这一个核心漏洞。
2. **职责极其纯粹**：
   - 所有关于车辆是否靠边、车头朝向、工单派发、强提示的物理调度细节，全部被隔离在 `xz-server` 内部；
   - `didi-server` 只认结果，无需感知底盘细节，架构边界极其清爽。
