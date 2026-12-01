# ThyroCore — Intelligent Endocrine Clinical Informatics Platform

**Student:** Shanmugathasan Sharugesan (Index: 10967210)
**Supervisor:** Ms. Nimesha Hewawasm
**Module:** PUSL3190 — Final-Year Software Engineering Computing Project

## Overview
ThyroCore is a dual-portal clinical informatics and multimodal machine learning platform engineered for chronic hypothyroidism, Hashimoto's thyroiditis, and secondary lipid metabolism monitoring.

- **Patient Self-Management Portal (`/patient`):** 60-minute post-Levothyroxine fasting lockout timer, 4-hour calcium/iron mineral spacing alerts, asynchronous lab PDF/photo scanner with **Human-in-the-Loop (HITL) Verification Modal**, target-band biomarker curves, daily symptom tracker, and pgvector ATA dietary RAG assistant.
- **Endocrinologist Clinical Dashboard (`/clinician`):** Cohort triage queue (`TSH > 10 mIU/L`), synchronized multi-analyte longitudinal timelines with **direct vertical titration milestone pins**, SHAP-explained XGBoost trajectory forecasting, EfficientNet-B0 ultrasound TI-RADS classification, and one-click PDF referral export.

## Multimodal ML Benchmark Results (Google Colab)
| Modality | Dataset Cohort | Winning Model | Test Accuracy | Test ROC-AUC | Sensitivity (Recall) | F1-Score |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| **Tabular Biomarkers** | UCI Thyroid (`3,772` train + SMOTE + Ref-Norm / `3,428` test) | **XGBoost (Tuned + HITL)** | **99.30%** | **0.9990** | **98.80%** | **0.9537** |
| **Ultrasound Vision** | DDTI (`341` SVG ROIs) + TN3k (`900` Mask ROIs) | **EfficientNet-B0 (Tuned)** | **87.46%** | **0.9164** | **83.33%** | **0.7937** |

## Quick Start (Docker Compose)
1. `docker compose up -d --build`
2. `docker compose exec api python seed_demo.py`
3. `cd frontend && npm install && npm run dev`
