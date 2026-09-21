import { useEffect, useState } from "react";

type ServiceState = "checking" | "online" | "offline";

export default function App() {
  const [serviceState, setServiceState] = useState<ServiceState>("checking");
  const [executionMode, setExecutionMode] = useState("unknown");

  useEffect(() => {
    let active = true;
    globalThis
      .fetch("/api/health/live")
      .then(async (response) => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return (await response.json()) as { execution_mode: string };
      })
      .then((body) => {
        if (!active) return;
        setServiceState("online");
        setExecutionMode(body.execution_mode);
      })
      .catch(() => {
        if (active) setServiceState("offline");
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <main className="shell">
      <section className="panel" aria-labelledby="page-title">
        <p className="eyebrow">CODI-71 · 工程基础</p>
        <h1 id="page-title">多智能体开发平台</h1>
        <p className="summary">
          把项目想法与资料转化为可审查、可追溯的技术方案。
        </p>
        <dl className="status-grid">
          <div>
            <dt>API 状态</dt>
            <dd className={`state-${serviceState}`}>{serviceState}</dd>
          </div>
          <div>
            <dt>模型模式</dt>
            <dd>{executionMode}</dd>
          </div>
        </dl>
        <p className="next-step">
          下一步将加入数据库迁移、登录和只读取本人任务的权限规则。
        </p>
      </section>
    </main>
  );
}
