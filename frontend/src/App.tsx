import './App.css';
import { useEffect, useState } from "react";

interface Metrics {
  hostname: string;
  version: string;
  os: string;
  responding_web_server: string;
  memory: {
    used: number;
    total: number;
    percent: number;
  };
  cpu: {
    model: string;
    cores: number;
    percent: number;
  };
}

function App() {
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [error, setError] = useState<string | null>(null);

  const fetchMetrics = () => {
    fetch("/metrics")
      .then((res) => {
        if (!res.ok) throw new Error(`Status ${res.status}`);
        return res.json();
      })
      .then((data: Metrics) => {
        setMetrics(data);
        setError(null);
      })
      .catch((err) => {
        setError(err.message);
      });
  };

  useEffect(() => {
    fetchMetrics();
    const interval = setInterval(fetchMetrics, 5000);
    return () => clearInterval(interval);
  }, []);

  if (error) {
    return (
      <div className="max-w-3xl mx-auto p-6 bg-slate-900 min-h-screen text-slate-200">
        <h1 className="text-2xl font-bold mb-4">Infrastructure Insight</h1>
        <div className="bg-red-400/10 border border-red-400 text-red-400 p-4 rounded-lg">
          Backend unreachable: {error}
        </div>
      </div>
    );
  }

  if (!metrics) {
    return (
      <div className="max-w-3xl mx-auto p-6 bg-slate-900 min-h-screen text-slate-200">
        <h1 className="text-2xl font-bold mb-4">Infrastructure Insight</h1>
        <p>Loading...</p>
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto p-6 bg-slate-900 min-h-screen text-slate-200">
      <h1 className="text-2xl font-bold mb-2">Infrastructure Insight</h1>
      <div className="inline-block bg-sky-400 text-slate-900 font-semibold px-3 py-1 rounded-full text-sm mb-6">
        Responding: {metrics.responding_web_server}
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
        <div className="bg-slate-800 rounded-xl p-5 animate-[fadeIn_0.4s_ease-in]">
          <h3 className="text-slate-400 text-xs uppercase tracking-wide mb-2">Host</h3>
          <p>{metrics.hostname}</p>
          <p>{metrics.os}</p>
        </div>
        <div className="bg-slate-800 rounded-xl p-5 animate-[fadeIn_0.4s_ease-in]">
          <h3 className="text-slate-400 text-xs uppercase tracking-wide mb-2">Version</h3>
          <p>{metrics.version}</p>
        </div>
        <div className="bg-slate-800 rounded-xl p-5 animate-[fadeIn_0.4s_ease-in]">
          <h3 className="text-slate-400 text-xs uppercase tracking-wide mb-2">Memory</h3>
          <p>{metrics.memory.percent}% used</p>
          <p>{(metrics.memory.used / 1024 ** 3).toFixed(2)} of {(metrics.memory.total / 1024 ** 3).toFixed(2)} GiB</p>
        </div>
        <div className="bg-slate-800 rounded-xl p-5 animate-[fadeIn_0.4s_ease-in]">
          <h3 className="text-slate-400 text-xs uppercase tracking-wide mb-2">CPU</h3>
          <p>{metrics.cpu.model}</p>
          <p>{metrics.cpu.cores} cores, {metrics.cpu.percent}% used</p>
        </div>
      </div>
    </div>
  );
}
export default App;