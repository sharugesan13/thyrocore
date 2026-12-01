"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import {
  Activity,
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  ShieldCheck,
  Stethoscope,
  User,
} from "lucide-react";
import { API_BASE } from "@/lib/api";

const SCREENER_QUESTIONS = [
  { id: "fatigue", label: "Persistent fatigue or sluggishness even after a full night's sleep" },
  { id: "cold", label: "Unusual sensitivity to cold hands, feet, or air-conditioned rooms" },
  { id: "brain_fog", label: "Brain fog, difficulty concentrating, or slowed memory recall" },
  { id: "joint_skin", label: "Joint/muscle stiffness, dry skin, or unexplained hair thinning" },
  { id: "weight", label: "Unexplained weight gain or difficulty losing weight despite normal diet" },
];

export default function HomeAuthPage() {
  const router = useRouter();
  const [authTab, setAuthTab] = useState<"login" | "register">("login");

  const [email, setEmail] = useState("dr.nimesha@thyrocore.io");
  const [password, setPassword] = useState("Clinician123!");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState<"PATIENT" | "CLINICIAN">("PATIENT");

  const [dateOfBirth, setDateOfBirth] = useState("1995-05-15");
  const [biologicalSex, setBiologicalSex] = useState<"FEMALE" | "MALE" | "INTERSEX">("FEMALE");
  const [diagnosis, setDiagnosis] = useState<
    "HYPOTHYROIDISM" | "HASHIMOTOS" | "SUBCLINICAL" | "POST_THYROIDECTOMY"
  >("HYPOTHYROIDISM");

  const [medicalLicenseNo, setMedicalLicenseNo] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [checkedSymptoms, setCheckedSymptoms] = useState<Record<string, boolean>>({});
  const [screenerSubmitted, setScreenerSubmitted] = useState(false);

  const selectedCount = Object.values(checkedSymptoms).filter(Boolean).length;

  function toggleSymptom(id: string) {
    setCheckedSymptoms((prev) => ({ ...prev, [id]: !prev[id] }));
    setScreenerSubmitted(false);
  }

  function applyDemo(targetRole: "CLINICIAN" | "PATIENT") {
    setAuthTab("login");
    setError(null);
    if (targetRole === "CLINICIAN") {
      setEmail("dr.nimesha@thyrocore.io");
      setPassword("Clinician123!");
    } else {
      setEmail("sarah.jenkins@thyrocore.io");
      setPassword("Patient123!");
    }
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const endpoint = authTab === "login" ? `${API_BASE}/auth/login` : `${API_BASE}/auth/register`;
      const payload =
        authTab === "login"
          ? { email, password }
          : role === "PATIENT"
          ? {
              email,
              password,
              full_name: fullName,
              role,
              date_of_birth: dateOfBirth,
              biological_sex: biologicalSex,
              diagnosis,
            }
          : {
              email,
              password,
              full_name: fullName,
              role,
              medical_license_no: medicalLicenseNo,
            };

      const res = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "Authentication failed. Check credentials or backend status.");
      }

      localStorage.setItem("thyrocore_token", data.access_token);
      localStorage.setItem("thyrocore_role", data.role);

      if (data.role === "CLINICIAN") {
        router.push("/clinician");
      } else {
        router.push("/patient");
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Unable to connect to ThyroCore API.");
    } finally {
      setLoading(false);
    }
  }

  const riskBadge =
    selectedCount >= 4
      ? {
          title: "Elevated Hypothyroid Symptom Cluster",
          color: "bg-rose-50 border-rose-200 text-rose-900",
          advice:
            "You reported 4 or more classic thyroid dysfunction indicators. Register below to log your labs (TSH, Free T4, Free T3) and track daily symptoms.",
        }
      : selectedCount >= 2
      ? {
          title: "Moderate Thyroid Symptom Overlap",
          color: "bg-amber-50 border-amber-200 text-amber-900",
          advice:
            "Multiple overlapping symptoms detected. Creating a patient profile lets you scan blood test reports and monitor hormone recovery bands.",
        }
      : {
          title: "Low Baseline Symptom Burden",
          color: "bg-emerald-50 border-emerald-200 text-emerald-900",
          advice:
            "Minimal hypothyroid symptoms reported. Register if you are already on Levothyroxine and need the 60-minute fasting timer and lab tracker.",
        };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-900 flex items-center justify-center p-4 md:p-8">
      <div className="max-w-5xl w-full grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
        <section className="lg:col-span-6 bg-slate-900 border border-slate-800 rounded-3xl p-6 md:p-7 text-white flex flex-col justify-between space-y-5">
          <div className="space-y-3">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-sky-500/10 border border-sky-500/30 text-sky-300 text-xs font-semibold">
              <ClipboardCheck className="w-3.5 h-3.5" />
              Pre-Registration Thyroid Self-Check
            </div>
            <h1 className="text-2xl font-bold tracking-tight">
              Check Your Thyroid Symptoms Before Signing Up
            </h1>
            <p className="text-xs text-slate-400 leading-relaxed">
              Not sure if you need longitudinal thyroid monitoring? Tick any symptoms you have
              experienced over the past 2 weeks for an instant screening summary.
            </p>

            <div className="space-y-2 pt-2">
              {SCREENER_QUESTIONS.map((q) => {
                const active = Boolean(checkedSymptoms[q.id]);
                return (
                  <button
                    key={q.id}
                    type="button"
                    onClick={() => toggleSymptom(q.id)}
                    className={`w-full text-left p-3 rounded-xl border text-xs flex items-start gap-2.5 transition ${
                      active
                        ? "bg-sky-950/60 border-sky-500 text-white"
                        : "bg-slate-800/60 border-slate-700/80 text-slate-300 hover:border-slate-600"
                    }`}
                  >
                    <CheckCircle2
                      className={`w-4 h-4 shrink-0 mt-0.5 ${
                        active ? "text-sky-400" : "text-slate-600"
                      }`}
                    />
                    <span>{q.label}</span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="space-y-3">
            <button
              type="button"
              onClick={() => setScreenerSubmitted(true)}
              className="w-full py-2.5 rounded-xl bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold transition"
            >
              Evaluate Symptom Score ({selectedCount} / {SCREENER_QUESTIONS.length} Selected)
            </button>

            {screenerSubmitted && (
              <div className={`rounded-2xl border p-4 space-y-2 text-xs ${riskBadge.color}`}>
                <p className="font-bold">{riskBadge.title}</p>
                <p className="leading-relaxed">{riskBadge.advice}</p>
                <button
                  type="button"
                  onClick={() => {
                    setAuthTab("register");
                    setRole("PATIENT");
                  }}
                  className="inline-flex items-center gap-1 font-bold underline pt-1"
                >
                  Continue to Patient Registration <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            )}
          </div>
        </section>

        <section className="lg:col-span-6 bg-white rounded-3xl p-6 md:p-8 shadow-2xl flex flex-col justify-between space-y-5">
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="p-2 rounded-xl bg-sky-600 text-white">
                  <Activity className="w-5 h-5" />
                </div>
                <div>
                  <h2 className="text-xl font-bold text-slate-900">ThyroCore</h2>
                  <p className="text-xs text-slate-500">Endocrine Clinical Informatics</p>
                </div>
              </div>

              <div className="inline-flex rounded-xl bg-slate-100 p-1 text-xs font-semibold">
                <button
                  type="button"
                  onClick={() => {
                    setAuthTab("login");
                    setError(null);
                  }}
                  className={`px-3 py-1.5 rounded-lg transition ${
                    authTab === "login"
                      ? "bg-white text-slate-900 shadow-sm"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  Sign In
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setAuthTab("register");
                    setError(null);
                  }}
                  className={`px-3 py-1.5 rounded-lg transition ${
                    authTab === "register"
                      ? "bg-white text-slate-900 shadow-sm"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  Register
                </button>
              </div>
            </div>

            {authTab === "login" && (
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => applyDemo("CLINICIAN")}
                  className="flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl border border-slate-200 hover:border-sky-600 hover:bg-sky-50 text-xs font-semibold text-slate-700 transition"
                >
                  <Stethoscope className="w-4 h-4 text-sky-600" />
                  Demo Doctor
                </button>
                <button
                  type="button"
                  onClick={() => applyDemo("PATIENT")}
                  className="flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl border border-slate-200 hover:border-emerald-600 hover:bg-emerald-50 text-xs font-semibold text-slate-700 transition"
                >
                  <User className="w-4 h-4 text-emerald-600" />
                  Demo Patient
                </button>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-3 text-xs">
              {authTab === "register" && (
                <>
                  <div>
                    <label className="font-semibold text-slate-700">Full Name</label>
                    <input
                      type="text"
                      required
                      placeholder="e.g. Nimal Perera"
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm focus:border-sky-600 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="font-semibold text-slate-700">Portal Role</label>
                    <select
                      value={role}
                      onChange={(e) => setRole(e.target.value as "PATIENT" | "CLINICIAN")}
                      className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm focus:border-sky-600 focus:outline-none"
                    >
                      <option value="PATIENT">Patient (Mobile Care &amp; Lab Scanner)</option>
                      <option value="CLINICIAN">Endocrinologist (Clinical Workstation)</option>
                    </select>
                  </div>

                  {role === "PATIENT" ? (
                    <div className="grid grid-cols-2 gap-2.5">
                      <div>
                        <label className="font-semibold text-slate-700">Date of Birth</label>
                        <input
                          type="date"
                          required
                          value={dateOfBirth}
                          onChange={(e) => setDateOfBirth(e.target.value)}
                          className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-xs focus:border-sky-600 focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="font-semibold text-slate-700">Biological Sex</label>
                        <select
                          value={biologicalSex}
                          onChange={(e) =>
                            setBiologicalSex(e.target.value as "FEMALE" | "MALE" | "INTERSEX")
                          }
                          className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-xs focus:border-sky-600 focus:outline-none"
                        >
                          <option value="FEMALE">Female</option>
                          <option value="MALE">Male</option>
                          <option value="INTERSEX">Intersex</option>
                        </select>
                      </div>
                      <div className="col-span-2">
                        <label className="font-semibold text-slate-700">Thyroid Diagnosis</label>
                        <select
                          value={diagnosis}
                          onChange={(e) =>
                            setDiagnosis(
                              e.target.value as
                                | "HYPOTHYROIDISM"
                                | "HASHIMOTOS"
                                | "SUBCLINICAL"
                                | "POST_THYROIDECTOMY"
                            )
                          }
                          className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-xs focus:border-sky-600 focus:outline-none"
                        >
                          <option value="HYPOTHYROIDISM">Primary Hypothyroidism</option>
                          <option value="HASHIMOTOS">Hashimoto&apos;s Thyroiditis</option>
                          <option value="SUBCLINICAL">Subclinical Hypothyroidism</option>
                          <option value="POST_THYROIDECTOMY">Post-Thyroidectomy</option>
                        </select>
                      </div>
                    </div>
                  ) : (
                    <div>
                      <label className="font-semibold text-slate-700">
                        SLMC / Medical License Number
                      </label>
                      <input
                        type="text"
                        required
                        placeholder="e.g. SLMC-40921"
                        value={medicalLicenseNo}
                        onChange={(e) => setMedicalLicenseNo(e.target.value)}
                        className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm focus:border-sky-600 focus:outline-none"
                      />
                    </div>
                  )}
                </>
              )}

              <div>
                <label className="font-semibold text-slate-700">Clinical Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm focus:border-sky-600 focus:outline-none"
                />
              </div>

              <div>
                <label className="font-semibold text-slate-700">Password</label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm focus:border-sky-600 focus:outline-none"
                />
              </div>

              {error && (
                <div className="flex items-start gap-2 rounded-xl bg-rose-50 border border-rose-200 p-3 text-rose-800">
                  <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>{error}</span>
                </div>
              )}

              <button
                type="submit"
                disabled={loading}
                className="w-full py-3 rounded-xl bg-slate-900 hover:bg-slate-800 text-white font-semibold text-sm transition disabled:opacity-50"
              >
                {loading
                  ? "Connecting..."
                  : authTab === "login"
                  ? "Sign In to ThyroCore"
                  : "Create ThyroCore Account"}
              </button>
            </form>
          </div>

          <div className="flex items-center justify-center gap-1.5 text-xs text-slate-500 pt-2 border-t border-slate-100">
            <ShieldCheck className="w-4 h-4 text-emerald-600" />
            <span>HITL-Verified Lab Ingestion &bull; Role-Isolated JWT</span>
          </div>
        </section>
      </div>
    </div>
  );
}
