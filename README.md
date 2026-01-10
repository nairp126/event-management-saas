<p align="center">
  <img src="https://img.shields.io/badge/Event%20Management-SaaS-blue?style=for-the-badge&logo=calendar" alt="Event Management SaaS" />
</p>

<h1 align="center">🎫 Event Management SaaS</h1>

<p align="center">
  <strong>Enterprise-grade event management and QR-based attendance tracking platform</strong>
</p>

<p align="center">
  <a href="#features">Features</a> •
  <a href="#architecture">Architecture</a> •
  <a href="#tech-stack">Tech Stack</a> •
  <a href="#quick-start">Quick Start</a> •
  <a href="#documentation">Docs</a> •
  <a href="#roadmap">Roadmap</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/React-18.2-61DAFB?style=flat-square&logo=react&logoColor=white" alt="React" />
  <img src="https://img.shields.io/badge/FastAPI-0.100+-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/AWS_CDK-2.x-FF9900?style=flat-square&logo=amazon-aws&logoColor=white" alt="AWS CDK" />
  <img src="https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/PostgreSQL-15-336791?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/TypeScript-5.x-3178C6?style=flat-square&logo=typescript&logoColor=white" alt="TypeScript" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/build-passing-brightgreen?style=flat-square" alt="Build Status" />
  <img src="https://img.shields.io/badge/license-MIT-blue?style=flat-square" alt="License" />
  <img src="https://img.shields.io/badge/PRs-welcome-brightgreen?style=flat-square" alt="PRs Welcome" />
</p>

---

## 📋 About

**Event Management SaaS** solves the chaos of manual event check-ins and scattered attendee data by providing a unified platform for event creation, QR-based attendance tracking, and real-time analytics. Built for organizations managing conferences, training sessions, and corporate events at scale.

---

## 🏗️ Architecture

```mermaid
flowchart TB
    subgraph Internet
        User[👤 User Browser]
        Mobile[📱 Mobile Scanner]
    end
    
    subgraph AWS Cloud
        subgraph CDN Layer
            CF[☁️ CloudFront]
            S3Static[📦 S3 Static Assets]
        end
        
        subgraph Application Layer
            ALB[⚖️ Application Load Balancer]
            subgraph Auto Scaling Group
                EC2A[🖥️ EC2 Instance]
                EC2B[🖥️ EC2 Instance]
            end
        end
        
        subgraph Data Layer
            RDS[(🐘 PostgreSQL RDS)]
            Redis[(⚡ ElastiCache Redis)]
            S3Data[📦 S3 Tickets/Reports]
        end
        
        subgraph Auth & Messaging
            Cognito[🔐 Cognito]
            SES[📧 SES Email]
            SQS[📨 SQS Queues]
        end
    end
    
    User --> CF
    CF --> S3Static
    User --> ALB
    Mobile --> ALB
    ALB --> EC2A
    ALB --> EC2B
    EC2A --> RDS
    EC2A --> Redis
    EC2A --> S3Data
    EC2A --> Cognito
    EC2A --> SES
    EC2A --> SQS
    EC2B --> RDS
```

### Request Flow

```mermaid
sequenceDiagram
    participant U as 👤 User
    participant CF as CloudFront
    participant ALB as Load Balancer
    participant API as FastAPI
    participant DB as PostgreSQL
    participant COG as Cognito
    
    U->>CF: Load React App
    CF-->>U: Static Assets (HTML/JS/CSS)
    U->>COG: Login (email/password)
    COG-->>U: JWT Tokens
    U->>ALB: API Request + Bearer Token
    ALB->>API: Route to FastAPI
    API->>COG: Validate JWT
    API->>DB: Query/Mutate Data
    DB-->>API: Result
    API-->>U: JSON Response
```

---

## ✨ Features

### 🎯 User Features

| Feature | Description |
|---------|-------------|
| **Event Management** | Create, publish, and manage events with custom settings |
| **QR Check-in** | Instant attendee verification via QR code scanning |
| **Attendee Management** | Bulk import, status tracking, communication tools |
| **Real-time Analytics** | Live attendance dashboards and trend analysis |
| **Ticket Generation** | Branded PDF tickets with unique QR codes |
| **Multi-Organization** | Isolated tenant environments with role-based access |
| **Report Exports** | CSV, PDF, and Excel exports for post-event analysis |

### ⚙️ Technical Highlights

| Highlight | Description |
|-----------|-------------|
| **Infrastructure as Code** | 8 AWS CDK stacks for reproducible deployments |
| **CI/CD Pipeline** | GitHub Actions + CodeDeploy with auto-rollback |
| **OIDC Authentication** | Credential-free GitHub → AWS authentication |
| **Multi-AZ Database** | PostgreSQL RDS with read replicas (prod) |
| **API-First Design** | 160+ REST endpoints with OpenAPI docs |
| **Secure by Default** | IMDSv2, KMS encryption, VPC isolation |

---

## 🛠️ Tech Stack

<table>
<tr>
<td align="center" width="25%">

**Frontend**

</td>
<td align="center" width="25%">

**Backend**

</td>
<td align="center" width="25%">

**Infrastructure**

</td>
<td align="center" width="25%">

**DevOps**

</td>
</tr>
<tr>
<td>

- React 18 + TypeScript
- TanStack Query
- React Router 6
- Tailwind CSS
- Axios
- Cognito SDK

</td>
<td>

- FastAPI
- SQLAlchemy ORM
- Alembic Migrations
- Pydantic v2
- boto3 (AWS SDK)
- Uvicorn

</td>
<td>

- AWS CDK (Python)
- VPC + Subnets
- RDS PostgreSQL 15
- ElastiCache Redis
- S3 + CloudFront
- Cognito + SES + SQS

</td>
<td>

- GitHub Actions
- AWS CodeDeploy
- OIDC Federation
- CloudWatch
- Secrets Manager
- SSM Parameter Store

</td>
</tr>
</table>

---

## 🚀 Quick Start

### Prerequisites

| Tool | Version | Purpose |
|------|---------|---------|
| Node.js | 18+ | Frontend development |
| Python | 3.11+ | Backend & CDK |
| AWS CLI | 2.x | AWS resource management |
| Docker | 20+ | Local database |

### Installation

```bash
# 1. Clone the repository
git clone https://github.com/your-org/event-management-saas.git
cd event-management-saas

# 2. Deploy Infrastructure (CDK)
cd cdk
pip install -r requirements.txt
npx cdk bootstrap aws://ACCOUNT_ID/REGION
npx cdk deploy --all

# 3. Setup Backend
cd ../backend
python -m venv venv
source venv/bin/activate  # Windows: .\venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env      # Configure environment variables
alembic upgrade head      # Run migrations
uvicorn app.main:app --reload

# 4. Setup Frontend
cd ../frontend
npm install
cp .env.example .env      # Configure Cognito IDs
npm start
```

### Environment Variables

<details>
<summary><strong>Backend (.env)</strong></summary>

```env
ENVIRONMENT=development
DATABASE_HOST=localhost
DATABASE_PORT=5432
DATABASE_NAME=attendance_db
DATABASE_USER=postgres
DATABASE_PASSWORD=your_password
COGNITO_USER_POOL_ID=us-east-1_xxxxx
COGNITO_APP_CLIENT_ID=xxxxxxxxxx
AWS_REGION=us-east-1
```

</details>

<details>
<summary><strong>Frontend (.env)</strong></summary>

```env
REACT_APP_API_URL=http://localhost:8000/api/v1
REACT_APP_COGNITO_USER_POOL_ID=us-east-1_xxxxx
REACT_APP_COGNITO_USER_POOL_CLIENT_ID=xxxxxxxxxx
```

</details>

---

## 📁 Project Structure

```
event-management-saas/
├── 📂 backend/                 # FastAPI Application
│   ├── app/
│   │   ├── api/               # REST endpoints
│   │   ├── core/              # Auth, security
│   │   ├── models/            # SQLAlchemy ORM
│   │   ├── services/          # Business logic
│   │   └── schemas/           # Pydantic models
│   ├── scripts/               # Deployment scripts
│   └── appspec.yml            # CodeDeploy config
│
├── 📂 frontend/                # React Application
│   ├── src/
│   │   ├── components/        # Reusable UI
│   │   ├── contexts/          # React Context (Auth)
│   │   ├── hooks/             # Custom hooks
│   │   ├── pages/             # Route components
│   │   └── services/          # API client layer
│   └── public/
│
├── 📂 cdk/                     # AWS Infrastructure
│   ├── stacks/
│   │   ├── network_stack.py   # VPC, Subnets, SGs
│   │   ├── identity_stack.py  # Cognito
│   │   ├── data_stack.py      # RDS, Redis
│   │   ├── compute_stack.py   # EC2, ALB, ASG
│   │   └── ...
│   └── app.py                 # CDK app entry
│
├── 📂 docs/                    # Documentation
│   ├── MASTER_SYSTEM_DOCUMENTATION.md
│   ├── BACKEND_API_REFERENCE.md
│   ├── FRONTEND_ARCHITECTURE_GUIDE.md
│   ├── INFRASTRUCTURE_REFERENCE.md
│   ├── CICD.md
│   └── FUTURE_ROADMAP.md
│
└── 📂 .github/
    └── workflows/
        └── deploy-cdk.yml     # CI/CD Pipeline
```

---

## 📖 Documentation

| Document | Description |
|----------|-------------|
| [Master System Documentation](docs/MASTER_SYSTEM_DOCUMENTATION.md) | Complete system overview and onboarding guide |
| [Infrastructure Reference](docs/INFRASTRUCTURE_REFERENCE.md) | AWS CDK stacks and service configurations |
| [Backend API Reference](docs/BACKEND_API_REFERENCE.md) | API endpoints, data flows, database schema |
| [Frontend Architecture](docs/FRONTEND_ARCHITECTURE_GUIDE.md) | React components, state management, hooks |
| [CI/CD Pipeline](docs/CICD.md) | GitHub Actions + CodeDeploy documentation |
| [Future Roadmap](docs/FUTURE_ROADMAP.md) | Planned features and enhancements |

---

## 🗺️ Roadmap

### Q1 2026 Priorities

- [ ] 🌙 **Dark Mode** — System-wide theme support
- [ ] 🔄 **Recurring Events** — Weekly/monthly event repetition
- [ ] 🔐 **Mandatory MFA** — Admin accounts require 2FA
- [ ] 🔑 **Social Login** — Google and Microsoft OAuth
- [ ] 💳 **Stripe Integration** — Subscription payments
- [ ] 📊 **User Analytics** — Feature usage tracking

### Future Enhancements

- Multi-language support (i18n)
- Mobile native apps
- Webhook system for integrations
- SSO/SAML for enterprise
- Multi-region deployment

See the full [Future Roadmap](docs/FUTURE_ROADMAP.md) for 69+ planned features.

---

## 🤝 Contributing

Contributions are welcome! Please read our contributing guidelines before submitting PRs.

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

<p align="center">
  <strong>Built with ❤️ for the event management community</strong>
</p>

<p align="center">
  <a href="#-event-management-saas">⬆️ Back to Top</a>
</p>