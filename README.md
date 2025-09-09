# Wiki OnePager

A lightweight Python CLI tool that generates a *structured one-page summary* of any topic from Wikipedia.  

It’s designed to give users:
-  A short *definition*
-  Key *must-know concepts* about the topic
-  Suggested *next steps / learning path*
-  Up to 2 *reference links* (Wikipedia + one external)

---

## Features

- Works with *any search query* (auto-resolves typos/disambiguation).
- Produces a *clean, structured output*:
  1. *Definition*
  2. *What to learn* (compact key points from important sections)
  3. *Next steps / learning path*
  4. *References* (max 2 links)
- Memory-light, fast, and customizable.
- Built with *Python 3.12+, requests, beautifulsoup4, sumy (optional)*.

---

## Installation

Clone the repo:
```bash
git clone https://github.com/MdjunaidMd/web-info-fetcher
cd wiki-onepager


Create and activate a virtual environment:

python -m venv .venv
# On Windows (PowerShell):
.venv\Scripts\Activate.ps1

# On macOS/Linux:
source .venv/bin/activate


Install dependencies:

pip install -r requirements.txt

 Optional: install sumy for better summarization.

pip install sumy

Usage
Basic query
python wiki_onepager.py "Quantum computing"

Force API mode with max words
python wiki_onepager.py "Elon Musk" --method api --sentences 3 --max-words 400

Save to file
python wiki_onepager.py "Isaac Newton" --out newton_summary.txt

🧩 Example Output
=== DEFINITION ===
Quantum computing is an area of computing that uses quantum-mechanical phenomena
such as superposition and entanglement to perform computation...

=== WHAT TO LEARN (compact) ===
Key concepts: qubits, superposition, entanglement, quantum gates
Algorithms: Shor’s algorithm, Grover’s algorithm
Applications: cryptography, optimization, physics simulation

=== NEXT STEPS / LEARNING PATH ===
- Prerequisites: Linear algebra, probability, classical algorithms, basic Python
- Start with high-level overviews, then study core math
- Hands-on: use IBM Qiskit tutorials and simulators

=== REFERENCES ===
1. https://en.wikipedia.org/wiki/Quantum_computing
2. https://some-external-link.com





