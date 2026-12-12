# Blockchain labs

Blockchain labs in Python, from proof of work to a decentralized application with
several nodes and encryption. Each lab builds on the previous one.

| # | Project | What it adds | Folder |
|---|---|---|---|
| 2 | Proof of Work | Mining with a nonce, difficulty, attack simulations | [lab2/](lab2/README.md) |
| 3 | Distributed blockchain (threads) | Several nodes mining in parallel, longest valid chain | [lab3/](lab3/README.md) |
| 4 | Distributed blockchain over HTTP | One Flask server per node, REST communication between nodes | [lab4/](lab4/README.md) |
| 5 | Confidentiality and signatures | AES + RSA encryption, digital envelope, signed transactions and blocks | [lab5/](lab5/README.md) |
| Exam | **Decentralized grade management (DApp)** | 5 actors with their own node, confidentiality, integrity, availability, online deployment | [grades_dapp/](grades_dapp/README.md) |

## Decentralized grade management (practical exam)

A school manages grades with a blockchain where every actor runs **their own node**
with its own copy of the chain:

| Actor | Rights |
|---|---|
| Teacher | Publishes grades, sees the grades they published |
| Students (Mohamed ElAmine, Sami) | See only their own grades |
| Registrar | Sees all the grades |
| Dean | Sees which student has a grade in which course, but not the value |

- **Confidentiality:** each grade is encrypted (AES) with its key encrypted (RSA) only for the student, the registrar and the teacher.
- **Integrity:** chained hashes, proof of work (difficulty 4), teacher signature on each grade, miner signature on each block, one grade per student per course that can never be replaced.
- **Availability:** every node keeps a full copy; a stopped node catches up with the longest valid chain when it restarts.

Run it locally:
```
cd grades_dapp
pip install -r requirements.txt
python start_network.py --fresh --open
```
It is also deployed on Render, one web service per actor (described in [render.yaml](render.yaml)).
Details, demonstration steps and deployment: [grades_dapp/README.md](grades_dapp/README.md).

## Repository structure

| Path | Content |
|---|---|
| `lab2/` to `lab5/` | Labs 2 to 5, each with its own README |
| `grades_dapp/` | Exam project: decentralized grade management |
| `render.yaml` | Render Blueprint for the exam project (5 services) |
| `labs/` | Lab sheets and provided examples |
| `reports/` | PDF reports of the labs |
| `submission/` | Submission zips |

Every project has its own `requirements.txt`: run `pip install -r requirements.txt`
in its folder (Python 3.10 or newer).
