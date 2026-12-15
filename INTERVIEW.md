# Interview preparation
## 60-second pitch
FulfillAI is a local prototype combining demand forecasting and order fulfillment. I use a random forest trained on synthetic daily sales to forecast seven days of demand, then compute a replenishment recommendation. Orders enter a priority heap, and Dijkstra finds shortest paths from the delivery zone to warehouses. I choose the closest warehouse with enough stock. SQLite transactions keep stock deduction and order status consistent, while locks coordinate concurrent requests. The dashboard exposes the decisions and route. The project is a prototype, not a production logistics system.

## Questions to practice
1. Why Dijkstra? All graph weights are nonnegative. A min heap selects the next closest node; stale entries are skipped. BFS only works for equal weights. For directed roads, run from warehouse or use reversed graph.
2. Why a heap? Efficient priority extraction O(log n); order ID breaks ties. Low priority starvation is possible in repeated urgent batches; aging could address this.
3. How do you prevent overselling? Read stock, choose warehouse, deduct and update order within one SQLite write transaction. BEGIN IMMEDIATE acquires a write reservation. RLock coordinates threads within one instance. A CHECK constraint prevents negative stock. Exceptions roll back.
4. Why SQLite? Easy local persistence, transactions, no external server. For higher throughput use PostgreSQL row locks, idempotency keys and a durable queue.
5. Why random forest? Nonlinear weekday/product effects, easy training. Weak trend extrapolation; compare against seasonal naive and gradient boosting on real data.
6. Why chronological split? Future data must not leak into training. MAE is average absolute error; RMSE penalizes large errors. Baseline is training mean, not a strong seasonal baseline.
7. What if nearest warehouse lacks stock? Filter candidates by quantity, select next closest; if none can fulfill, mark UNFULFILLED. No split shipment.
8. How is cancellation safe? Check status in transaction, restore only fulfilled stock, mark cancelled. Second cancellation cannot restore twice.
9. Is this globally optimal? No. Greedy per-order selection may hurt later orders. Min-cost flow or optimization across batches could improve it.
10. How would you scale? Separate forecast jobs, durable message broker, stateless APIs, relational DB with row-level locking, monitoring and idempotency. Measure before changing architecture.

## Learning exercises before claiming ownership
Trace North to East (direct 24 vs via Central 21). Explain heap tuples and transaction rollback. Change a graph edge and add a test. Add a seasonal-naive baseline and compare MAE. Run the demo, inspect Swagger and explain each API. Implement one improvement yourself and commit it. Do not claim unaided authorship or real-world impact.
