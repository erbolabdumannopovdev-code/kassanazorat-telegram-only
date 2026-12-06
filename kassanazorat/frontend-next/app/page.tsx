"use client";

import { useEffect, useState } from "react";
import { motion } from "framer-motion";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

interface RegisterInfo {
  register_id: string;
  device_id: string;
  status: string;
  bypass_count: number;
  pos_mismatch_count: number;
  current_queue: number;
}

export default function HomePage() {
  const [registers, setRegisters] = useState<RegisterInfo[]>([]);
  const [accuracyStatus, setAccuracyStatus] = useState("o'lchanmagan");
  const [presenter, setPresenter] = useState(false);

  async function refresh() {
    try {
      const res = await fetch(`${API_BASE}/api/v1/registers`);
      const data = await res.json();
      setRegisters(data.registers || []);
      setAccuracyStatus(data.accuracy_status || "o'lchanmagan");
    } catch {
      // Backend ishga tushirilmagan bo'lsa jim qoladi
    }
  }

  async function triggerSim(scenario: string, registerId = "kassa-1") {
    await fetch(`${API_BASE}/api/v1/simulator/trigger`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scenario, register_id: registerId })
    });
    await refresh();
  }

  useEffect(() => {
    refresh();
  }, []);

  return (
    <div className="min-h-screen bg-[#F5F5F7] text-[#1D1D1F]">
      <header className="sticky top-0 z-20 border-b border-gray-200 bg-white/85 px-6 py-4 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between">
          <div className="flex items-center gap-3">
            <h1 className="text-xl font-bold tracking-tight">KassaNazorat</h1>
            <span className="rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-800">
              Real aniqlik: {accuracyStatus}
            </span>
          </div>
          <button
            onClick={() => setPresenter(!presenter)}
            className="rounded-xl border border-gray-300 bg-white px-4 py-2 text-xs font-semibold hover:bg-gray-100"
          >
            {presenter ? "Oddiy rejim" : "Presenter rejimi"}
          </button>
        </div>
      </header>

      <main className="mx-auto grid max-w-6xl gap-6 p-6">
        <div className="grid gap-4 md:grid-cols-3">
          {registers.map((reg) => (
            <motion.div
              key={reg.register_id}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
              className="rounded-2xl border border-gray-200 bg-white p-5 shadow-sm"
            >
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold uppercase">{reg.register_id}</h2>
                <span className="rounded-full bg-gray-100 px-2.5 py-0.5 text-xs font-medium">
                  {reg.status}
                </span>
              </div>
              <div className="mt-3 grid grid-cols-2 gap-2 text-center text-xs font-semibold">
                <div className="rounded-xl border border-dashed border-emerald-600 bg-emerald-50 p-3 text-emerald-700">
                  Yashil: Skaner
                </div>
                <div className="rounded-xl border border-dashed border-red-600 bg-red-50 p-3 text-red-700">
                  Qizil: Paket ({reg.bypass_count})
                </div>
              </div>
              <p className="mt-3 text-xs text-gray-500">
                Navbat: {reg.current_queue} kishi | POS xato: {reg.pos_mismatch_count}
              </p>
            </motion.div>
          ))}
        </div>

        <div className="rounded-2xl border border-gray-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 text-base font-semibold">4 stsenariyli simulyator</h2>
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => triggerSim("normal_scan")}
              className="rounded-xl bg-[#0071E3] px-4 py-2 text-xs font-semibold text-white"
            >
              Normal skan
            </button>
            <button
              onClick={() => triggerSim("bypass_scan")}
              className="rounded-xl bg-red-600 px-4 py-2 text-xs font-semibold text-white"
            >
              Bypass skan
            </button>
            <button
              onClick={() => triggerSim("queue_long")}
              className="rounded-xl border border-gray-300 bg-white px-4 py-2 text-xs font-semibold"
            >
              5+ kishilik navbat
            </button>
            <button
              onClick={() => triggerSim("pos_mismatch")}
              className="rounded-xl border border-gray-300 bg-white px-4 py-2 text-xs font-semibold"
            >
              POS mos kelmaslik
            </button>
          </div>
        </div>
      </main>
    </div>
  );
}
