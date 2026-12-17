# xz-server 即时物流任务状态图

## 说明

即时物流任务的状态流转分为两个维度：

1. 正常履约流程：描述任务从规划、首公里接驳、干线自动驾驶、末公里接驳到最终完成的过程。
2. 取消流程：描述取消请求如何从正常履约状态切入取消终态。

取消是正常履约流程的旁路，不在主状态图中展开。`CANCELING_PARK` 是取消流程专属的安全靠边中间态，也只在取消状态图中展示。

状态定义位于 [`pkg/dispatch/state.go`](../../xz-server/pkg/dispatch/state.go)。

## 正常履约主状态图

```mermaid
stateDiagram-v2
    [*] --> PLANNING: 车端接单成功并落库

    PLANNING --> FAILED: 规划超过20秒或规划失败
    PLANNING --> REMOTE_FIRST_MILE: 起点A到自驾起点A'偏差大于5m
    PLANNING --> AUTONAV_GOING: 起点A到自驾起点A'偏差小于等于5m

    REMOTE_FIRST_MILE --> AUTONAV_GOING: 首公里接驳完成并确认发车

    AUTONAV_GOING --> PENDING_PARK: 到达B'且B'到终点B偏差小于等于5m
    AUTONAV_GOING --> REMOTE_LAST_MILE: 到达B'且B'到终点B偏差大于5m

    PENDING_PARK --> FINISHED: 完成靠边并确认到达
    REMOTE_LAST_MILE --> FINISHED: 末公里送达并确认到达

    FINISHED --> [*]
    FAILED --> [*]
```

### 正常流程说明

| 状态 | 业务含义 |
| --- | --- |
| `PLANNING` | 车端已经确认接单，正在进行高精地图算路和轨迹搜索。 |
| `REMOTE_FIRST_MILE` | 原始起点 A 距离自驾起点 A' 超过 5 米，需要远遥将车辆接入自动驾驶路网。 |
| `AUTONAV_GOING` | 路线已经就绪或车辆正在执行干线自动驾驶。是否已经实际发车还需结合 `departed_at` 判断。 |
| `REMOTE_LAST_MILE` | 车辆已经到达自驾终点 B'，但 B' 距离真实终点 B 超过 5 米，需要远遥完成末公里送达。 |
| `PENDING_PARK` | 车辆已经到达终点附近，等待远遥靠边并人工确认到达。 |
| `FINISHED` | 正常履约完成，任务进入终态并释放车辆运力。 |
| `FAILED` | 发车前下发或规划失败，任务进入终态并释放车辆运力。 |

车端路线回传后，系统根据 A 到 A' 的距离选择 `REMOTE_FIRST_MILE` 或 `AUTONAV_GOING`。相关逻辑位于 [`immediate_route_service.go`](../../xz-server/api/internal/task/service/immediate_route_service.go)。

定时扫描只处理 `AUTONAV_GOING` 状态。车辆距离 B' 不超过 10 米时，再根据 B' 到 B 是否在 5 米内，进入 `PENDING_PARK` 或 `REMOTE_LAST_MILE`。相关逻辑位于 [`immediate_task_service.go`](../../xz-server/api/internal/task/service/immediate_task_service.go)。

## 取消状态图

```mermaid
stateDiagram-v2
    state "发车前状态" as BEFORE_DEPART
    state "在途状态" as EN_ROUTE

    [*] --> BEFORE_DEPART
    [*] --> EN_ROUTE

    BEFORE_DEPART --> CANCELED: 取消任务并立即释放车辆

    EN_ROUTE --> CANCELING_PARK: 下发缓停并创建取消靠边工单
    CANCELING_PARK --> CANCELED: 操作员确认安全靠边

    CANCELED --> [*]

    note right of BEFORE_DEPART
        CREATED
        PLANNING
    end note

    note right of EN_ROUTE
        REMOTE_FIRST_MILE
        AUTONAV_GOING
        REMOTE_LAST_MILE
        PENDING_PARK
    end note
```

### 取消流程说明

| 当前阶段 | 取消后的流转 | 原因 |
| --- | --- | --- |
| `CREATED`、`PLANNING` | 直接进入 `CANCELED` | 车辆尚未进入公开道路行驶，可以直接撤单并释放运力。 |
| `REMOTE_FIRST_MILE`、`AUTONAV_GOING`、`REMOTE_LAST_MILE`、`PENDING_PARK` | 先进入 `CANCELING_PARK` | 车辆已经在途或正在靠边，必须先缓停并由远遥人员安全停靠。 |
| `CANCELING_PARK` | 确认靠边后进入 `CANCELED` | 靠边确认完成后才能结束任务并释放车辆运力。 |

取消状态的分类由 `dispatch.IsEnRouteState` 定义，取消分流由 `ImmediateTaskService.CancelTaskWithExtIDAndScene` 实现。

## 补充流转

变更目的地不属于普通取消流程：

- 同一任务变更目的地时，如果任务处于 `REMOTE_LAST_MILE`，会重新进入 `AUTONAV_GOING`，并清理旧目的地的末公里工单。
- 跨任务变更目的地时，旧任务进入 `CANCELED`，新任务直接以 `AUTONAV_GOING` 状态接管车辆，二者在同一数据库事务中完成交接。

## 当前实现注意点

1. `CREATED` 已定义，但当前创建逻辑在车端下发成功后直接以 `PLANNING` 落库，下发失败则直接以 `FAILED` 落库，因此正常数据中基本不会出现 `CREATED`。
2. `AUTONAV_GOING` 同时表示“路线就绪、等待发车”和“已经发车”，需要通过 `departed_at` 区分。
3. `PENDING_PARK` 的正常完成动作目前是 `DEEM_ARRIVAL`。`PARK_COMPLETED` 实际只接受 `CANCELING_PARK`，接口动作名称与注释存在不一致。
4. 即时物流列表和内部查询的部分状态注释尚未包含 `PENDING_PARK`、`CANCELING_PARK`。
