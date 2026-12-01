import json
import os
import xml.etree.ElementTree as ET
import cv2
import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from sklearn.metrics import accuracy_score, classification_report, roc_auc_score
from sklearn.model_selection import train_test_split
from torch.utils.data import DataLoader, Dataset
from torchvision import models, transforms

BASE_DIR = os.path.dirname(__file__)
MODEL_PATH = os.path.join(BASE_DIR, "..", "artifacts", "tirads_resnet18.pt")
DDTI_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "..", "datasets", "ddti"))
TN3K_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "..", "datasets", "tn3k"))


def parse_ddti_samples(ddti_dir: str) -> list[tuple[str, tuple[int, int, int, int], int]]:
    samples = []
    if not os.path.exists(ddti_dir):
        return samples

    for fname in sorted(os.listdir(ddti_dir)):
        if not fname.endswith(".xml"):
            continue
        xml_path = os.path.join(ddti_dir, fname)
        try:
            root = ET.parse(xml_path).getroot()
        except ET.ParseError:
            continue

        tirads_el = root.find("tirads")
        if tirads_el is None or not (tirads_el.text and tirads_el.text.strip()):
            continue

        tirads_raw = tirads_el.text.strip().lower()
        label = 1 if any(k in tirads_raw for k in ["4", "5"]) else 0
        case_num = (root.findtext("number") or fname.replace(".xml", "")).strip()

        for mark in root.findall("mark"):
            img_idx = (mark.findtext("image") or "1").strip()
            svg_text = mark.findtext("svg")
            img_path = os.path.join(ddti_dir, f"{case_num}_{img_idx}.jpg")
            if not (svg_text and os.path.exists(img_path)):
                continue

            try:
                polygons = json.loads(svg_text)
                pts = [
                    (int(p["x"]), int(p["y"]))
                    for poly in polygons
                    for p in poly.get("points", [])
                ]
                if len(pts) < 3:
                    continue
                xs, ys = zip(*pts)
                bbox = (max(0, min(xs) - 10), max(0, min(ys) - 10), max(xs) + 10, max(ys) + 10)
                samples.append((img_path, bbox, label))
            except Exception:
                continue
    return samples


def parse_tn3k_samples(tn3k_dir: str, split: str = "trainval", limit: int = 400) -> list[tuple[str, tuple[int, int, int, int], int]]:
    img_dir = os.path.join(tn3k_dir, f"{split}-image")
    mask_dir = os.path.join(tn3k_dir, f"{split}-mask")
    samples = []
    if not (os.path.exists(img_dir) and os.path.exists(mask_dir)):
        return samples

    for fname in sorted(os.listdir(img_dir))[:limit]:
        if not fname.lower().endswith((".jpg", ".png")):
            continue
        img_path = os.path.join(img_dir, fname)
        mask_path = os.path.join(mask_dir, fname)
        if not os.path.exists(mask_path):
            continue

        mask = cv2.imread(mask_path, cv2.IMREAD_GRAYSCALE)
        if mask is None:
            continue
        ys, xs = np.where(mask > 127)
        if len(xs) < 10:
            continue

        h, w = mask.shape
        x1, y1 = max(0, int(xs.min()) - 10), max(0, int(ys.min()) - 10)
        x2, y2 = min(w, int(xs.max()) + 10), min(h, int(ys.max()) + 10)
        area_ratio = ((x2 - x1) * (y2 - y1)) / float(w * h)
        aspect_ratio = (y2 - y1) / max(1.0, float(x2 - x1))
        label = 1 if (aspect_ratio > 1.05 or area_ratio > 0.14) else 0
        samples.append((img_path, (x1, y1, x2, y2), label))
    return samples


class ThyroidROIdataset(Dataset):
    def __init__(self, records, transform=None):
        self.records = records
        self.transform = transform

    def __len__(self):
        return len(self.records)

    def __getitem__(self, idx):
        img_path, (x1, y1, x2, y2), label = self.records[idx]
        img = Image.open(img_path).convert("RGB")
        w, h = img.size
        crop = img.crop((max(0, x1), max(0, y1), min(w, x2), min(h, y2)))
        if self.transform:
            crop = self.transform(crop)
        return crop, torch.tensor(label, dtype=torch.long)


def train_and_evaluate_ultrasound_model(epochs: int = 4) -> dict:
    ddti_records = parse_ddti_samples(DDTI_DIR)
    tn3k_train_records = parse_tn3k_samples(TN3K_DIR, split="trainval", limit=450)
    tn3k_test_records = parse_tn3k_samples(TN3K_DIR, split="test", limit=150)

    if ddti_records:
        ddti_train, ddti_test = train_test_split(
            ddti_records,
            test_size=0.25,
            random_state=42,
            stratify=[r[2] for r in ddti_records],
        )
    else:
        ddti_train, ddti_test = [], []

    train_records = ddti_train + tn3k_train_records
    test_records = ddti_test + tn3k_test_records
    if not train_records:
        raise FileNotFoundError("No DDTI or TN3k ultrasound records found in datasets/.")

    tf_train = transforms.Compose([
        transforms.Resize((128, 128)),
        transforms.RandomHorizontalFlip(),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])
    tf_eval = transforms.Compose([
        transforms.Resize((128, 128)),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
    ])

    train_loader = DataLoader(ThyroidROIdataset(train_records, tf_train), batch_size=32, shuffle=True)
    test_loader = DataLoader(ThyroidROIdataset(test_records, tf_eval), batch_size=32, shuffle=False)

    device = torch.device("cpu")
    model = models.resnet18(weights=models.ResNet18_Weights.DEFAULT)
    model.fc = nn.Linear(model.fc.in_features, 2)
    model = model.to(device)

    optimizer = torch.optim.Adam(model.parameters(), lr=3e-4)
    criterion = nn.CrossEntropyLoss()

    model.train()
    for _ in range(epochs):
        for x_batch, y_batch in train_loader:
            optimizer.zero_grad()
            loss = criterion(model(x_batch), y_batch)
            loss.backward()
            optimizer.step()

    model.eval()
    y_true, y_pred, y_prob = [], [], []
    with torch.no_grad():
        for x_batch, y_batch in test_loader:
            logits = model(x_batch)
            probs = torch.softmax(logits, dim=1)[:, 1]
            preds = torch.argmax(logits, dim=1)
            y_true.extend(y_batch.tolist())
            y_pred.extend(preds.tolist())
            y_prob.extend(probs.tolist())

    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    torch.save(model.state_dict(), MODEL_PATH)

    return {
        "ddti_annotated_rois": len(ddti_records),
        "tn3k_sampled_rois": len(tn3k_train_records) + len(tn3k_test_records),
        "train_samples": len(train_records),
        "test_samples": len(test_records),
        "resnet18_accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "resnet18_roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "classification_report": classification_report(y_true, y_pred, digits=4),
    }
