# TMF921 Intent Translation Dataset (NL ↔ JSON-LD)

[![Dataset Status](https://img.shields.io/badge/Status-Validation_Stage-orange)](#)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9+-blue.svg)](#)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](#)

A high-fidelity synthetic dataset of paired **Natural Language Intents** and **TMF921 JSON-LD Expressions** for 5G/6G autonomous network management research.

## 🚀 Overview

This repository contains the pipeline and artifacts for generating a ~10,000 record dataset. It bridges the gap between human-readable requirements and the formal TMF921 Intent Management API (v5.0.0).

### Key Features
- **Zero Hallucination**: TMF921 structures are generated programmatically via a template engine.
- **Multi-Persona NL**: Augmentation covers Engineer, Enterprise, Vertical, and Natural personas.
- **Rigorous Validation**: Every pair passes a 3-gate pipeline (Structural, Linguistic, and Semantic).
- **Domain Coverage**: 7 primary domains (Slicing, QoS, Coverage, Energy, Mobility, Security, Edge).

## 📂 Project Structure

```text
├── 1_generate_seeds.py     # Gold seed generation (LLM)
├── 2_generate_templates.py # Programmatic TMF921 generation
├── 3_augment_nl.py         # NL phrasing augmentation (LLM)
├── 4_validate.py           # 3-gate validation pipeline
├── 5_assemble.py           # Final dataset splitting & dedup
├── src/                    # Core logic (Validators, Templates, LLM Client)
├── config/                 # Domain taxonomies and LLM prompts
└── methodology.md          # Detailed scientific approach
```

## 🛠 Usage

### 1. Prerequisites
- NVIDIA GPU (24GB+ VRAM recommended for local LLM)
- Python 3.9+
- [llama.cpp](https://github.com/ggerganov/llama.cpp) for local inference

### 2. Setup
```bash
bash 0_setup.sh
source .venv/bin/activate
```

### 3. Execution
The pipeline runs in stages. Ensure `llama-server` is running before starting stages 1, 3, or 4.

```bash
python 1_generate_seeds.py     # Generate 200 gold seeds
python 2_generate_templates.py # Generate 2,500 TMF921 templates
python 3_augment_nl.py         # Generate persona-based NL
python 4_validate.py           # Run the validation gates
python 5_assemble.py           # Finalize dataset
```

## 📊 Dataset Specification

| Feature | Value |
|---------|-------|
| **Total Records** | ~10,000 |
| **Format** | JSON-LD (TMF921 compatible) |
| **Structure** | Flat Record (nl_intent, tmf921_intent, metadata) |
| **Splits** | 80/10/10 (Train/Val/Test) |

## 📖 Methodology

For a deep dive into the scientific approach, sampling strategies, and validation logic, please refer to [methodology.md](./methodology.md).

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.
