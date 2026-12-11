# Cow Wisdom Web Server (Wisecow)

![Deployed Wisecow App](./deployed.png)

## Architecture (Direct Access via Host Port)

This deployment uses **kind** with `extraPortMappings` to expose the NGINX Ingress Controller directly on host ports 80/443, enabling access to `https://wisecow.local` without port-forwarding.

```
┌─────────────────────────────────────────────────────────────────┐
│                    Browser / curl                                │
│                  https://wisecow.local (port 443)               │
└──────────────────────────┬──────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│              Kind Control-Plane Node (127.0.0.1)                │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │  NGINX Ingress Controller (hostPort 80/443)               │  │
│  │  - TLS Termination (wisecow-tls secret)                   │  │
│  │  - HTTP → HTTPS Redirect                                  │  │
│  │  - Host-based routing: wisecow.local → wisecow-svc:4499  │  │
│  └──────────────────────────┬────────────────────────────────┘  │
└─────────────────────────────┼────────────────────────────────────┘
                              │
                              ▼
                    ┌─────────────────────┐
                    │ wisecow-svc         │
                    │ (ClusterIP:4499)    │
                    └──────────┬──────────┘
                               │
                   ┌───────────┴───────────┐
                   ▼                       ▼
              ┌─────────┐             ┌─────────┐
              │wisecow-1│             │wisecow-2│
              │ Pod     │             │ Pod     │
              └─────────┘             └─────────┘
```

A simple HTTP server that serves "cow wisdom" using `fortune` and `cowsay`.

## Prerequisites (Local)

```bash
sudo apt install fortune-mod cowsay -y
```

## Local Usage

```bash
./wisecow.sh
# Point browser to http://localhost:4499
```

---

## Containerization & Kubernetes Deployment

### Project Structure

```
wisecow/
├── Dockerfile                 # Container image definition
├── wisecow.sh                 # Application entrypoint
├── generate-tls.sh            # TLS certificate generator
├── k8s/
│   ├── namespace.yaml         # devops namespace
│   ├── deployment.yaml        # Deployment (2 replicas)
│   ├── service.yaml           # ClusterIP service (port 4499)
│   ├── ingress.yaml           # Ingress with TLS termination
│   └── tls-secret.yaml        # TLS secret template
└── .github/workflows/ci-cd.yaml  # GitHub Actions CI/CD
```

### Docker Image

**Build locally:**
```bash
docker build -t ghcr.io/<owner>/wisecow:latest .
docker push ghcr.io/<owner>/wisecow:latest
```

---

## Kubernetes Deployment (EKS)

### Prerequisites

- EKS cluster running
- `nginx-ingress-controller` installed in cluster
- `kubectl` configured for target cluster
- AWS CLI configured with EKS permissions

### One-Time Setup

#### 1. Generate TLS Certificate

```bash
./generate-tls.sh
# Follow output instructions to create Kubernetes secret
```

Or manually:
```bash
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout tls.key -out tls.crt -subj "/CN=wisecow.local"

kubectl create secret tls wisecow-tls \
  --cert=tls.crt --key=tls.key -n devops
```

#### 2. Create Namespace & Apply Manifests

```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl apply -f k8s/ingress.yaml
```

#### 3. Configure DNS

Point `wisecow.local` to the Ingress controller's external IP/hostname:
```bash
kubectl get ingress -n devops
# Add DNS record: wisecow.local -> <EXTERNAL-IP>
```

### Access Application

```bash
# HTTPS (with TLS)
curl -k https://wisecow.local

# Or add to /etc/hosts for local testing:
echo "<INGRESS-IP> wisecow.local" | sudo tee -a /etc/hosts
```

---

## CI/CD Pipeline (GitHub Actions)

### Workflow: `.github/workflows/ci-cd.yaml`

**Triggers:** Push to `main` branch

**Jobs:**
1. **build-and-push**: Build multi-arch Docker image → push to GHCR
2. **deploy**: Update EKS deployment with new image tag

### Required GitHub Secrets

| Secret | Description |
|--------|-------------|
| `AWS_ACCESS_KEY_ID` | IAM user with EKS access |
| `AWS_SECRET_ACCESS_KEY` | IAM secret key |
| `AWS_REGION` | AWS region (e.g., `us-east-1`) |
| `EKS_CLUSTER_NAME` | EKS cluster name |
| `GITHUB_TOKEN` | Auto-provided for GHCR push |

### IAM Policy for Deploy User

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "eks:DescribeCluster",
        "eks:ListClusters"
      ],
      "Resource": "*"
    }
  ]
}
```

---

## TLS Implementation (Challenge Goal)

- **Termination**: TLS terminated at Ingress (nginx)
- **Certificate**: Self-signed for `wisecow.local` (365 days)
- **Secret**: Kubernetes TLS secret `wisecow-tls` in `devops` namespace
- **Redirect**: HTTP → HTTPS enforced via `nginx.ingress.kubernetes.io/ssl-redirect: "true"`

### For Production (Let's Encrypt)

Replace self-signed cert with cert-manager + Let's Encrypt:
```yaml
# Add to ingress.yaml annotations:
cert-manager.io/cluster-issuer: letsencrypt-prod
```

---

## Verification

```bash
# Check deployment
kubectl get pods -n devops -l app=wisecow

# Check service
kubectl get svc -n devops

# Check ingress
kubectl get ingress -n devops

# Test endpoint
curl -k https://wisecow.local
```

---

## License

MIT License - see LICENSE file.
