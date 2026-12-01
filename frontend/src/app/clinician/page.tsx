"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Activity,
  AlertCircle,
  BrainCircuit,
  Download,
  LogOut,
  PlusCircle,
  Sparkles,
  Syringe,
} from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { API_BASE, getAuthHeaders } from "@/lib/api";

interface TriageItem {
  patient_id: string;
  full_name: string;
  diagnosis: string;
  triage_status: "CRITICAL" | "MONITOR" | "STABLE";
  latest_tsh: string | null;
  latest_ft4: string | null;
  active_dosage_mcg: string | null;
  latest_tirads: string | null;
  subtherapeutic_risk: string | null;
}

interface TimelineData {
  patient_id: string;
  full_name: string;
  diagnosis: string;
  triage_status: string;
  known_allergies: string[];
  lab_series: Array<{
    test_date: string;
    tsh_miu_l: string | null;
    ft4_ng_dl: string | null;
    ft3_pg_ml: string | null;
  }>;
  titration_pins: Array<{
    id: string;
    previous_dosage_mcg: string;
    new_dosage_mcg: string;
    effective_date: string;
    clinical_rationale: string | null;
  }>;
}

interface ForecastResult {
  model_version: string;
  subtherapeutic_risk_score: number;
  est_weeks_to_euthyroid: number;
  shap_feature_weights: Record<string, number>;
}

export default function ClinicianDashboardPage() {
  const router = useRouter();
  const [queue, setQueue] = useState<TriageItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [timeline, setTimeline] = useState<TimelineData | null>(null);

  const [forecast, setForecast] = useState<ForecastResult | null>(null);
  const [forecastLoading, setForecastLoading] = useState(false);

  const [newDose, setNewDose] = useState("100");
  const [effectiveDate, setEffectiveDate] = useState(new Date().toISOString().slice(0, 10));
  const [rationale, setRationale] = useState("");
  const [savingPin, setSavingPin] = useState(false);

  async function loadQueue() {
    const res = await fetch(`${API_BASE}/clinician/triage-queue`, { headers: getAuthHeaders() });
    if (res.status === 401) {
      router.push("/");
      return;
    }
    if (res.ok) {
      const list: TriageItem[] = await res.json();
      setQueue(list);
      if (list.length > 0 && !selectedId) {
        setSelectedId(list[0].patient_id);
      }
    }
  }

  async function loadTimeline(patientId: string) {
    const res = await fetch(`${API_BASE}/clinician/patients/${patientId}/timeline`, {
      headers: getAuthHeaders(),
    });
    if (res.ok) {
      setTimeline(await res.json());
    }
  }

  async function runForecast(patientId: string) {
    setForecastLoading(true);
    const res = await fetch(`${API_BASE}/analytics/patients/${patientId}/forecast`, {
      method: "POST",
      headers: getAuthHeaders(),
    });
    setForecastLoading(false);
    if (res.ok) {
      setForecast(await res.json());
    }
  }

  useEffect(() => {
    loadQueue();
  }, []);

  useEffect(() => {
    if (selectedId) {
      setForecast(null);
      loadTimeline(selectedId);
      runForecast(selectedId);
    }
  }, [selectedId]);

  async function handleCreateTitrationPin(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedId || !rationale.trim()) return;
    setSavingPin(true);
    const res = await fetch(`${API_BASE}/clinician/patients/${selectedId}/titrate`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(),
      },
      body: JSON.stringify({
        new_dosage_mcg: Number(newDose),
        effective_date: effectiveDate,
        clinical_rationale: rationale,
      }),
    });
    setSavingPin(false);
    if (res.ok) {
      setRationale("");
      loadTimeline(selectedId);
      loadQueue();
      runForecast(selectedId);
    }
  }

  async function handleExportPdf() {
    if (!selectedId) return;
    const res = await fetch(`${API_BASE}/clinician/patients/${selectedId}/summary.pdf`, {
      headers: getAuthHeaders(),
    });
    if (!res.ok) return;
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `ThyroCore_Referral_${selectedId}.pdf`;
    a.click();
  }

  const mergedChartData = (() => {
    if (!timeline) return [];
    const map = new Map<string, Record<string, string | number | null>>();
    for (const l of timeline.lab_series) {
      map.set(l.test_date, {
        date: l.test_date,
        TSH: l.tsh_miu_l ? Number(l.tsh_miu_l) : null,
        FT4: l.ft4_ng_dl ? Number(l.ft4_ng_dl) : null,
      });
    }
    for (const p of timeline.titration_pins) {
      if (!map.has(p.effective_date)) {
        map.set(p.effective_date, { date: p.effective_date, TSH: null, FT4: null });
      }
    }
    return Array.from(map.values()).sort((a, b) =>
      String(a.date).localeCompare(String(b.date))
    );
  })();

  const badgeColors: Record<string, string> = {
    CRITICAL: "bg-rose-100 text-rose-800 border-rose-200",
    MONITOR: "bg-amber-100 text-amber-800 border-amber-200",
    STABLE: "bg-emerald-100 text-emerald-800 border-emerald-200",
  };

  return (
    <div className="min-h-screen flex flex-col bg-slate-100">
      <header className="bg-slate-900 text-white px-6 py-3.5 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <Activity className="w-5 h-5 text-sky-400" />
          <span className="font-bold tracking-tight">ThyroCore</span>
          <span className="text-xs text-slate-400">| Endocrinologist Clinical Workstation</span>
        </div>
        <button
          onClick={() => {
            localStorage.clear();
            router.push("/");
          }}
          className="text-xs text-slate-300 hover:text-white flex items-center gap-1.5"
        >
          <LogOut className="w-4 h-4" /> Sign Out
        </button>
      </header>

      <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 gap-6 p-6 max-w-7xl w-full mx-auto">
        <aside className="lg:col-span-4 bg-white rounded-2xl border border-slate-200 p-4 shadow-sm space-y-3 h-fit">
          <div className="flex items-center justify-between">
            <h2 className="font-bold text-sm text-slate-900">Cohort Triage Queue</h2>
            <span className="text-xs text-slate-500">{queue.length} Patients</span>
          </div>

          <div className="space-y-2">
            {queue.map((p) => (
              <button
                key={p.patient_id}
                onClick={() => setSelectedId(p.patient_id)}
                className={`w-full text-left p-3.5 rounded-xl border transition ${
                  selectedId === p.patient_id
                    ? "border-sky-600 bg-sky-50/60"
                    : "border-slate-200 hover:bg-slate-50"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-sm text-slate-900">{p.full_name}</span>
                  <span
                    className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${
                      badgeColors[p.triage_status]
                    }`}
                  >
                    {p.triage_status}
                  </span>
                </div>
                <p className="text-xs text-slate-500 mt-0.5">{p.diagnosis}</p>
                <div className="mt-2 flex flex-wrap gap-2 text-[11px] text-slate-700">
                  <span>
                    TSH: <strong>{p.latest_tsh ?? "-"}</strong> mIU/L
                  </span>
                  <span>&bull;</span>
                  <span>
                    Dose: <strong>{p.active_dosage_mcg ?? "-"}</strong> mcg
                  </span>
                  {p.latest_tirads && (
                    <>
                      <span>&bull;</span>
                      <span className="text-purple-700 font-semibold">{p.latest_tirads}</span>
                    </>
                  )}
                </div>
              </button>
            ))}
          </div>
        </aside>

        <main className="lg:col-span-8 space-y-6">
          {timeline && (
            <>
              <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm flex flex-wrap items-center justify-between gap-4">
                <div>
                  <div className="flex items-center gap-2.5">
                    <h1 className="text-xl font-bold text-slate-900">{timeline.full_name}</h1>
                    <span
                      className={`text-xs font-bold px-2.5 py-0.5 rounded-full border ${
                        badgeColors[timeline.triage_status]
                      }`}
                    >
                      {timeline.triage_status}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 mt-1">
                    Diagnosis: {timeline.diagnosis} &bull; Allergies:{" "}
                    {timeline.known_allergies.length > 0
                      ? timeline.known_allergies.join(", ")
                      : "None"}
                  </p>
                </div>

                <button
                  onClick={handleExportPdf}
                  className="px-4 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold flex items-center gap-2"
                >
                  <Download className="w-4 h-4" />
                  Export Referral PDF
                </button>
              </div>

              <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="font-bold text-sm text-slate-900">
                    Synchronized Longitudinal Biomarker &amp; Titration Timeline
                  </h2>
                  <span className="text-xs text-rose-600 font-medium flex items-center gap-1">
                    <Syringe className="w-3.5 h-3.5" /> Dashed pins = Levothyroxine dose adjustments
                  </span>
                </div>

                <div className="h-72 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={mergedChartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                      <YAxis yAxisId="left" tick={{ fontSize: 11 }} />
                      <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend />
                      <Line
                        yAxisId="left"
                        type="monotone"
                        dataKey="TSH"
                        name="TSH (mIU/L)"
                        stroke="#0284c7"
                        strokeWidth={2.5}
                        connectNulls
                      />
                      <Line
                        yAxisId="right"
                        type="monotone"
                        dataKey="FT4"
                        name="Free T4 (ng/dL)"
                        stroke="#10b981"
                        strokeWidth={2.5}
                        connectNulls
                      />
                      {timeline.titration_pins.map((pin) => (
                        <ReferenceLine
                          key={pin.id}
                          yAxisId="left"
                          x={pin.effective_date}
                          stroke="#e11d48"
                          strokeDasharray="4 4"
                          label={{
                            value: `${pin.previous_dosage_mcg}→${pin.new_dosage_mcg}mcg`,
                            position: "top",
                            fill: "#be123c",
                            fontSize: 11,
                          }}
                        />
                      ))}
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="bg-white rounded-2xl border border-purple-200 p-5 shadow-sm space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <BrainCircuit className="w-4 h-4 text-purple-600" />
                    <h3 className="font-bold text-sm text-slate-900">
                      XGBoost Biomarker Trajectory &amp; SHAP Risk Attribution
                    </h3>
                  </div>
                  <button
                    type="button"
                    onClick={() => selectedId && runForecast(selectedId)}
                    disabled={forecastLoading}
                    className="text-xs px-3 py-1 rounded-lg bg-purple-50 hover:bg-purple-100 text-purple-700 font-semibold flex items-center gap-1"
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    {forecastLoading ? "Scoring..." : "Recompute Forecast"}
                  </button>
                </div>

                {forecast && (
                  <div className="space-y-3">
                    <div className="grid grid-cols-3 gap-3 text-xs">
                      <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                        <p className="text-slate-500">Sub-Therapeutic Risk</p>
                        <p className="text-lg font-bold text-slate-900 mt-0.5">
                          {(forecast.subtherapeutic_risk_score * 100).toFixed(1)}%
                        </p>
                      </div>
                      <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                        <p className="text-slate-500">Est. Euthyroid Window</p>
                        <p className="text-lg font-bold text-sky-700 mt-0.5">
                          {forecast.est_weeks_to_euthyroid} Weeks
                        </p>
                      </div>
                      <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                        <p className="text-slate-500">Model Checkpoint</p>
                        <p className="text-xs font-mono font-semibold text-slate-800 mt-1.5">
                          {forecast.model_version}
                        </p>
                      </div>
                    </div>

                    <div className="space-y-1.5">
                      <p className="text-[11px] font-semibold uppercase text-slate-500">
                        SHAP Feature Contribution Weights
                      </p>
                      <div className="grid grid-cols-2 md:grid-cols-3 gap-2 text-xs">
                        {Object.entries(forecast.shap_feature_weights).map(([feat, weight]) => (
                          <div
                            key={feat}
                            className="flex items-center justify-between px-2.5 py-1.5 rounded-lg bg-slate-50 border border-slate-200"
                          >
                            <span className="font-mono text-slate-700">{feat}</span>
                            <span
                              className={`font-mono font-bold ${
                                weight > 0 ? "text-rose-600" : "text-emerald-600"
                              }`}
                            >
                              {weight > 0 ? `+${weight.toFixed(3)}` : weight.toFixed(3)}
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                )}
              </div>

              <form
                onSubmit={handleCreateTitrationPin}
                className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4"
              >
                <div className="flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 text-sky-600" />
                  <h3 className="font-bold text-sm text-slate-900">
                    Drop New Titration Milestone Pin
                  </h3>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                  <div>
                    <label className="font-semibold text-slate-700">New Levothyroxine Dose (mcg)</label>
                    <input
                      type="number"
                      step="0.5"
                      required
                      value={newDose}
                      onChange={(e) => setNewDose(e.target.value)}
                      className="mt-1 w-full border rounded-lg px-3 py-2"
                    />
                  </div>
                  <div>
                    <label className="font-semibold text-slate-700">Effective Date</label>
                    <input
                      type="date"
                      required
                      value={effectiveDate}
                      onChange={(e) => setEffectiveDate(e.target.value)}
                      className="mt-1 w-full border rounded-lg px-3 py-2"
                    />
                  </div>
                  <div className="md:col-span-3">
                    <label className="font-semibold text-slate-700">Clinical Rationale</label>
                    <input
                      type="text"
                      required
                      placeholder="e.g., Persistent TSH > 10 mIU/L; titrating to 100 mcg fasting."
                      value={rationale}
                      onChange={(e) => setRationale(e.target.value)}
                      className="mt-1 w-full border rounded-lg px-3 py-2"
                    />
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={savingPin}
                  className="px-4 py-2 rounded-xl bg-sky-600 hover:bg-sky-700 text-white text-xs font-semibold flex items-center gap-1.5"
                >
                  <PlusCircle className="w-4 h-4" />
                  {savingPin ? "Pinning to Timeline..." : "Pin Dosage Adjustment to Graph"}
                </button>
              </form>
            </>
          )}
        </main>
      </div>
    </div>
  );
}
