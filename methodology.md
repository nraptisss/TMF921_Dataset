# Scientific Methodology: NL ↔ TMF921 Intent Dataset Generation

This document outlines the systematic approach used to create the TMF921 Intent Translation Dataset, a high-fidelity synthetic collection of paired Natural Language (NL) intents and TMF921 JSON-LD expressions designed for 5G/6G autonomous network research.

## 1. Problem Formulation
In Intent-Driven Management (IDM), a primary challenge is the translation of high-level business or operational goals into structured, machine-interpretable formats. TMF921 (Intent Management API) provides the industry-standard JSON-LD schema for this, but lacks large-scale, paired training data. Our methodology addresses this gap by combining **programmatic structural generation** with **generative AI linguistic augmentation**.

## 2. Dataset Architecture
The methodology follows a four-stage pipeline designed to maximize both structural accuracy (high precision) and linguistic diversity (high recall).

### Stage 1: Gold Seed Generation
- **Goal**: Establish a baseline of 200 "Gold Standard" pairs across 7 primary network domains (e.g., Slicing, QoS, Energy Efficiency).
- **Process**: LLMs are prompted with the full TMF921 specification and a domain-specific persona. 
- **Validation**: Every seed is subjected to a "Gate 1" structural check. Failed seeds are discarded or manually corrected to ensure 100% adherence to the TMF921 v5.0.0 ontology.

### Stage 2: Programmatic Template Engine
To avoid the risk of "structured hallucination" (where an LLM produces invalid JSON-LD), the core of the dataset (~10,000 records) is derived from a pure Python simulation engine.
- **IntentBuilder**: A state machine that constructs JSON-LD arrays by sampling from a defined **Domain Taxonomy**.
- **Parameter Sampling**: Values for latency, throughput, and reliability are sampled from realistic 5G/6G ranges (e.g., URLLC vs. eMBB) to maintain scientific validity.

### Stage 3: Persona-Driven NL Augmentation
For each programmatically generated TMF921 object, we generate multiple NL phrasings using a local LLM (Qwen 3.5 35B) across four distinct personas:
1. **Operator Engineer**: Highly technical, uses industry jargon (e.g., "SLA", "NSSI").
2. **Enterprise Customer**: Outcome-focused, business-oriented.
3. **Vertical Industry**: Focused on specific use cases (e.g., "V2X", "MEC").
4. **Natural/Casual**: Conversational, non-technical phrasing.

### Stage 4: Three-Gate Validation Pipeline
Every record must pass three sequential quality gates:
1. **Gate 1 (Structural)**: Validates JSON-LD syntax and TMF921 ontology compliance.
2. **Gate 2 (NL Quality)**: Heuristic checks for length, repetition, and the presence of technical leakage (e.g., making sure the LLM doesn't mention "JSON-LD" in the NL intent).
3. **Gate 3 (Semantic Alignment)**: An LLM-as-a-Judge compares the NL intent against the TMF921 object to ensure the meaning was preserved during augmentation.

## 3. Hardware & Compute
- **Inference**: Local execution via `llama.cpp` on NVIDIA RTX 6000 Ada (50GB VRAM). 
- **Model**: Qwen3.5-35B-A3B (MoE) quantized to 4-bit (UD-Q4_K_XL) for balanced performance and accuracy.

## 4. Evaluation Metrics
The final dataset is analyzed for:
- **Structural Validity**: % of records passing TMF921 schema checks.
- **Linguistic Diversity**: Self-BLEU and Type-Token Ratio (TTR) across personas.
- **Semantic Coverage**: Distribution across the 24 sub-domains of the 5G/6G taxonomy.
