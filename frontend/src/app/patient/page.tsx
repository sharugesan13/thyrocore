"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Activity,
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Clock,
  FileUp,
  LogOut,
  MessageSquare,
  Pill,
  Send,
  ShieldCheck,
} from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { API_BASE, getAuthHeaders } from "@/lib/api";

interface LabRecord {
  id: string;
  test_date: string;
  tsh_miu_l: string | null;
  ft4_ng_dl: string | null;
  ft3_pg_ml: string | null;
}

interface StagedPayload {
  detected_date?: string | null;
  extraction_mode?: string;
  biomarkers?: Array<{
    name: string;
    value: number | null;
    unit: string | null;
    flag: string;
  }>;
}

interface RagReply {
  answer: string;
  sources: string[];
  safety_disclaimer: string;
}

export default function PatientPortalPage() {
  const router = useRouter();
  const [labs, setLabs] = useState<LabRecord[]>([]);
  const [lockoutSeconds, setLockoutSeconds] = useState<number>(0);
  const [pillTakenAt, setPillTakenAt] = useState<string | null>(null);

  const [uploading, setUploading] = useState(false);
  const [stagedDocId, setStagedDocId] = useState<string | null>(null);
  const [ocrStatus, setOcrStatus] = useState<string | null>(null);
  const [hitlOpen, setHitlOpen] = useState(false);
  const [formDate, setFormDate] = useState(new Date().toISOString().slice(0, 10));
  const [formTsh, setFormTsh] = useState("");
  const [formFt4, setFormFt4] = useState("");
  const [formFt3, setFormFt3] = useState("");
  const [formTpo, setFormTpo] = useState("");
  const [confirmed, setConfirmed] = useState(false);

  const [fatigue, setFatigue] = useState(3);
  const [coldIntolerance, setColdIntolerance] = useState(2);
  const [jointPain, setJointPain] = useState(2);
  const [weightKg, setWeightKg] = useState("64.5");
  const [symptomSaved, setSymptomSaved] = useState(false);

  const [ragQuestion, setRagQuestion] = useState("");
  const [ragLoading, setRagLoading] = useState(false);
  const [ragReply, setRagReply] = useState<RagReply | null>(null);

  async function fetchLabs() {
    const res = await fetch(`${API_BASE}/patient/labs`, { headers: getAuthHeaders() });
    if (res.status === 401) {
      router.push("/");
      return;
    }
    if (res.ok) {
      setLabs(await res.json());
    }
  }

  useEffect(() => {
    fetchLabs();
  }, []);

  useEffect(() => {
    if (lockoutSeconds <= 0) return;
    const timer = setInterval(() => {
      setLockoutSeconds((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [lockoutSeconds]);

  function triggerPillTaken() {
    setPillTakenAt(new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }));
    setLockoutSeconds(60 * 60);
  }

  async function handleFileUpload(file: File) {
    setUploading(true);
    setOcrStatus("QUEUED");
    const fd = new FormData();
    fd.append("file", file);

    const res = await fetch(`${API_BASE}/patient/labs/upload`, {
      method: "POST",
      headers: getAuthHeaders(),
      body: fd,
    });
    if (!res.ok) {
      setUploading(false);
      alert("Upload failed. Ensure file is PDF, PNG, or JPG.");
      return;
    }
    const doc = await res.json();
    setStagedDocId(doc.id);

    const poll = setInterval(async () => {
      const statusRes = await fetch(`${API_BASE}/patient/labs/${doc.id}`, {
        headers: getAuthHeaders(),
      });
      if (!statusRes.ok) return;
      const updated = await statusRes.json();
      setOcrStatus(updated.ocr_status);

      if (updated.ocr_status === "AWAITING_HITL" || updated.ocr_status === "FAILED") {
        clearInterval(poll);
        setUploading(false);
        const payload: StagedPayload = updated.raw_ocr_payload || {};
        const findVal = (label: string) => {
          const item = payload.biomarkers?.find((b) => b.name === label);
          return item && item.value !== null ? String(item.value) : "";
        };
        setFormTsh(findVal("TSH"));
        setFormFt4(findVal("Free T4"));
        setFormFt3(findVal("Free T3"));
        setFormTpo(findVal("Anti-TPO"));
        setConfirmed(false);
        setHitlOpen(true);
      }
    }, 1200);
  }

  async function handleConfirmHITL() {
    if (!stagedDocId || !confirmed) return;
    const res = await fetch(`${API_BASE}/patient/labs/${stagedDocId}/verify`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(),
      },
      body: JSON.stringify({
        test_date: formDate,
        tsh_miu_l: formTsh ? Number(formTsh) : null,
        ft4_ng_dl: formFt4 ? Number(formFt4) : null,
        ft3_pg_ml: formFt3 ? Number(formFt3) : null,
        anti_tpo_iu_ml: formTpo ? Number(formTpo) : null,
        confirm_accuracy: true,
      }),
    });
    if (res.ok) {
      setHitlOpen(false);
      setStagedDocId(null);
      setOcrStatus(null);
      fetchLabs();
    }
  }

  async function handleSaveSymptoms(e: React.FormEvent) {
    e.preventDefault();
    const res = await fetch(`${API_BASE}/patient/symptoms`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(),
      },
      body: JSON.stringify({
        fatigue,
        cold_intolerance: coldIntolerance,
        joint_pain: jointPain,
        weight_kg: weightKg ? Number(weightKg) : null,
      }),
    });
    if (res.ok) {
      setSymptomSaved(true);
      setTimeout(() => setSymptomSaved(false), 3000);
    }
  }

  async function askRag(presetQuestion?: string) {
    const q = (presetQuestion ?? ragQuestion).trim();
    if (!q) return;
    setRagQuestion(q);
    setRagLoading(true);
    const res = await fetch(`${API_BASE}/patient/nutrition-assistant`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...getAuthHeaders(),
      },
      body: JSON.stringify({ question: q }),
    });
    setRagLoading(false);
    if (res.ok) {
      setRagReply(await res.json());
    }
  }

  const mins = Math.floor(lockoutSeconds / 60);
  const secs = lockoutSeconds % 60;
  const chartData = labs.map((l) => ({
    date: l.test_date,
    TSH: l.tsh_miu_l ? Number(l.tsh_miu_l) : null,
    FT4: l.ft4_ng_dl ? Number(l.ft4_ng_dl) : null,
  }));

  return (
    <div className="max-w-lg mx-auto min-h-screen bg-slate-50 pb-16">
      <header className="bg-white border-b border-slate-200 px-5 py-4 flex items-center justify-between sticky top-0 z-10">
        <div>
          <h1 className="text-lg font-bold text-slate-900">ThyroCore Patient</h1>
          <p className="text-xs text-slate-500">Levothyroxine 75 mcg &bull; Daily Adherence</p>
        </div>
        <button
          onClick={() => {
            localStorage.clear();
            router.push("/");
          }}
          className="p-2 text-slate-500 hover:text-slate-900"
          title="Sign Out"
        >
          <LogOut className="w-5 h-5" />
        </button>
      </header>

      <main className="p-4 space-y-5">
        <section className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Pill className="w-5 h-5 text-sky-600" />
              <h2 className="font-semibold text-slate-900 text-sm">Morning Chrono-Medication</h2>
            </div>
            <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-sky-50 text-sky-700">
              Fasted Required
            </span>
          </div>

          {lockoutSeconds > 0 ? (
            <div className="rounded-xl bg-amber-50 border border-amber-200 p-4 space-y-1">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-amber-900 uppercase flex items-center gap-1.5">
                  <Clock className="w-4 h-4" /> Breakfast & Coffee Lockout
                </span>
                <span className="font-mono text-lg font-bold text-amber-800">
                  {String(mins).padStart(2, "0")}:{String(secs).padStart(2, "0")}
                </span>
              </div>
              <p className="text-xs text-amber-800">
                Dose logged at {pillTakenAt}. Keep Iron, Calcium & multivitamins 4 hours away.
              </p>
            </div>
          ) : (
            <button
              onClick={triggerPillTaken}
              className="w-full py-3 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-sm flex items-center justify-center gap-2 transition"
            >
              <CheckCircle2 className="w-4 h-4" />
              Tap &ldquo;Pill Taken&rdquo; (Start 60-Min Fast Timer)
            </button>
          )}
        </section>

        <section className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-slate-900 text-sm">Smart Lab Report Scanner</h2>
            <span className="text-[11px] text-slate-500">PDF / PNG / JPG</span>
          </div>
          <label className="flex flex-col items-center justify-center border-2 border-dashed border-slate-300 rounded-xl p-5 cursor-pointer hover:border-sky-500 transition">
            <FileUp className="w-6 h-6 text-sky-600 mb-1" />
            <span className="text-xs font-medium text-slate-700">
              {uploading ? `Processing OCR (${ocrStatus})...` : "Upload Blood Report for Extraction"}
            </span>
            <input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg"
              className="hidden"
              disabled={uploading}
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) handleFileUpload(file);
              }}
            />
          </label>
        </section>

        <section className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-slate-900 text-sm">TSH Recovery Trajectory</h2>
            <span className="text-[11px] font-medium text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-full">
              Target: 0.45–4.50 mIU/L
            </span>
          </div>
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <ReferenceArea y1={0.45} y2={4.5} fill="#10b981" fillOpacity={0.14} />
                <Line
                  type="monotone"
                  dataKey="TSH"
                  stroke="#0284c7"
                  strokeWidth={2.5}
                  dot={{ r: 4 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </section>

        <form
          onSubmit={handleSaveSymptoms}
          className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200 space-y-3"
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Activity className="w-4 h-4 text-purple-600" />
              <h2 className="font-semibold text-slate-900 text-sm">Daily Symptom Checker</h2>
            </div>
            {symptomSaved && (
              <span className="text-xs font-semibold text-emerald-600">Logged to Chart!</span>
            )}
          </div>

          <div className="space-y-2.5 text-xs">
            <div>
              <div className="flex justify-between font-medium text-slate-700">
                <span>Fatigue / Brain Fog</span>
                <span>{fatigue} / 5</span>
              </div>
              <input
                type="range"
                min={1}
                max={5}
                value={fatigue}
                onChange={(e) => setFatigue(Number(e.target.value))}
                className="w-full accent-sky-600"
              />
            </div>

            <div>
              <div className="flex justify-between font-medium text-slate-700">
                <span>Cold Intolerance</span>
                <span>{coldIntolerance} / 5</span>
              </div>
              <input
                type="range"
                min={1}
                max={5}
                value={coldIntolerance}
                onChange={(e) => setColdIntolerance(Number(e.target.value))}
                className="w-full accent-sky-600"
              />
            </div>

            <div>
              <div className="flex justify-between font-medium text-slate-700">
                <span>Joint / Muscle Stiffness</span>
                <span>{jointPain} / 5</span>
              </div>
              <input
                type="range"
                min={1}
                max={5}
                value={jointPain}
                onChange={(e) => setJointPain(Number(e.target.value))}
                className="w-full accent-sky-600"
              />
            </div>

            <div className="flex items-center justify-between pt-1">
              <label className="font-medium text-slate-700">Body Weight (kg)</label>
              <input
                type="number"
                step="0.1"
                value={weightKg}
                onChange={(e) => setWeightKg(e.target.value)}
                className="w-24 border rounded-lg px-2.5 py-1 text-right"
              />
            </div>
          </div>

          <button
            type="submit"
            className="w-full py-2 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold transition"
          >
            Save Today&apos;s Symptom Check-In
          </button>
        </form>

        <section className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200 space-y-3">
          <div className="flex items-center gap-2">
            <BookOpen className="w-4 h-4 text-emerald-600" />
            <h2 className="font-semibold text-slate-900 text-sm">
              Thyroid Food, Allergy &amp; AI RAG Guide
            </h2>
          </div>

          <div className="grid grid-cols-2 gap-2 text-[11px]">
            <div className="p-2.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-900">
              <p className="font-bold">Beneficial Co-Factors</p>
              <p className="mt-0.5">Selenium (Brazil nuts) &amp; Zinc support T4&rarr;T3 conversion.</p>
            </div>
            <div className="p-2.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-900">
              <p className="font-bold">4-Hour Chelation Buffer</p>
              <p className="mt-0.5">Space Iron, Calcium, Soy &amp; raw cabbage/goitrogens.</p>
            </div>
          </div>

          <div className="flex flex-wrap gap-1.5">
            {[
              "Can I drink coffee 20 mins after my pill?",
              "When can I take my iron supplement?",
              "Are broccoli and cabbage safe?",
            ].map((chip) => (
              <button
                key={chip}
                type="button"
                onClick={() => askRag(chip)}
                className="text-[11px] px-2.5 py-1 rounded-full bg-slate-100 hover:bg-sky-50 text-slate-700 hover:text-sky-700 border border-slate-200 transition"
              >
                {chip}
              </button>
            ))}
          </div>

          <div className="flex gap-2">
            <input
              type="text"
              placeholder="Ask about food, allergies, or pill spacing..."
              value={ragQuestion}
              onChange={(e) => setRagQuestion(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") askRag();
              }}
              className="flex-1 text-xs border rounded-xl px-3 py-2 focus:border-sky-600 focus:outline-none"
            />
            <button
              type="button"
              disabled={ragLoading}
              onClick={() => askRag()}
              className="px-3 py-2 rounded-xl bg-sky-600 hover:bg-sky-700 text-white disabled:opacity-50"
            >
              <Send className="w-4 h-4" />
            </button>
          </div>

          {ragReply && (
            <div className="rounded-xl bg-sky-50/70 border border-sky-200 p-3.5 space-y-1.5 text-xs">
              <div className="flex items-center gap-1.5 font-semibold text-sky-900">
                <MessageSquare className="w-3.5 h-3.5" />
                <span>ATA Guideline Assistant</span>
              </div>
              <p className="text-slate-800 leading-relaxed">{ragReply.answer}</p>
              <p className="text-[10px] text-slate-500">
                Sources: {ragReply.sources.join(" • ")}
              </p>
              <p className="text-[10px] italic text-amber-800">{ragReply.safety_disclaimer}</p>
            </div>
          )}
        </section>
      </main>

      {hitlOpen && (
        <div className="fixed inset-0 bg-slate-950/60 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4 shadow-2xl">
            <div className="flex items-center gap-2 text-amber-700">
              <AlertTriangle className="w-5 h-5" />
              <h3 className="font-bold text-base text-slate-900">
                Human-in-the-Loop Lab Verification
              </h3>
            </div>
            <p className="text-xs text-slate-600">
              Confirm or correct the scanned biomarkers below before committing to your permanent clinical record.
            </p>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="col-span-2">
                <label className="font-semibold text-slate-700">Test Date</label>
                <input
                  type="date"
                  value={formDate}
                  onChange={(e) => setFormDate(e.target.value)}
                  className="mt-1 w-full border rounded-lg px-2.5 py-1.5"
                />
              </div>
              <div>
                <label className="font-semibold text-slate-700">TSH (mIU/L)</label>
                <input
                  type="number"
                  step="0.001"
                  value={formTsh}
                  onChange={(e) => setFormTsh(e.target.value)}
                  placeholder="e.g. 4.20"
                  className="mt-1 w-full border rounded-lg px-2.5 py-1.5"
                />
              </div>
              <div>
                <label className="font-semibold text-slate-700">Free T4 (ng/dL)</label>
                <input
                  type="number"
                  step="0.001"
                  value={formFt4}
                  onChange={(e) => setFormFt4(e.target.value)}
                  placeholder="e.g. 1.15"
                  className="mt-1 w-full border rounded-lg px-2.5 py-1.5"
                />
              </div>
              <div>
                <label className="font-semibold text-slate-700">Free T3 (pg/mL)</label>
                <input
                  type="number"
                  step="0.001"
                  value={formFt3}
                  onChange={(e) => setFormFt3(e.target.value)}
                  placeholder="e.g. 2.90"
                  className="mt-1 w-full border rounded-lg px-2.5 py-1.5"
                />
              </div>
              <div>
                <label className="font-semibold text-slate-700">Anti-TPO (IU/mL)</label>
                <input
                  type="number"
                  step="0.01"
                  value={formTpo}
                  onChange={(e) => setFormTpo(e.target.value)}
                  placeholder="e.g. 34.0"
                  className="mt-1 w-full border rounded-lg px-2.5 py-1.5"
                />
              </div>
            </div>

            <label className="flex items-start gap-2 text-xs text-slate-700 pt-1 cursor-pointer">
              <input
                type="checkbox"
                checked={confirmed}
                onChange={(e) => setConfirmed(e.target.checked)}
                className="mt-0.5"
              />
              <span>I have verified these values match my official laboratory report.</span>
            </label>

            <div className="flex gap-2 pt-2">
              <button
                type="button"
                onClick={() => setHitlOpen(false)}
                className="flex-1 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={!confirmed}
                onClick={handleConfirmHITL}
                className="flex-1 py-2 rounded-lg bg-sky-600 text-white text-xs font-semibold flex items-center justify-center gap-1 disabled:opacity-40"
              >
                <ShieldCheck className="w-4 h-4" />
                Confirm &amp; Save
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
