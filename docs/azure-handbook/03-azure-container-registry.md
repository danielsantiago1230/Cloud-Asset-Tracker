# 03 — Azure Container Registry

[Handbook index](README.md) · [Previous: Docker](02-docker-containerization.md) · [Next: Container Apps](04-azure-container-apps.md)

## Objective and status

Store the application image in Azure Container Registry (ACR). Use an authenticated image source for the Azure Container Apps deployment.

**Status: COMPLETE, as reported in the project task record.** Registry provisioning and image upload were reported as successful. This documentation session did not inspect Azure or repeat that workflow.

## Prerequisites

Complete Chapters 01 and 02. Select the intended subscription. Use `rg-cloudlab-dev` in Canada Central. Build `cloud-asset-tracker:local` for AMD64. Use a globally unique registry name with 5–50 alphanumeric characters.

Resource creation requires suitable Azure permissions. Image upload also requires data access permissions. For a registry using standard RBAC permissions, `AcrPush` permits push and pull. `AcrPull` permits pull. If the registry uses repository permissions with attribute-based access control (ABAC), select the corresponding repository roles instead. See [Microsoft's ACR role guidance](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-rbac-built-in-roles-overview).

## Concepts and design

A registry is the service that stores images. A repository groups image versions, such as `cloud-asset-tracker`. An image contains filesystem layers and runtime metadata. A tag, such as `0.1.0`, names an image version within a repository.

Images reuse layers to reduce transfers. SHA256 digests identify content. A tag is mutable: a later push can point it to different content. A digest identifies specific content. Record the manifest digest for a release. Prefer a digest when a deployment must use exactly that image.

ACR separates the image build from application execution. The developer pushes the image. The deployed Container App pulls it with a user-assigned managed identity. A registry is required for this workflow because Azure cannot pull an image from the developer's local Docker cache.

| Tier | General use |
| --- | --- |
| Basic | Small lab with modest storage and transfer needs |
| Standard | More included storage and image throughput |
| Premium | Higher capacity and features such as private endpoints and geo-replication |

Basic fits the initial learning workload. Review [tier features and limits](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-skus) before changing the design.

Microsoft Entra authentication identifies the operator. RBAC controls permitted actions. Shared administrator credentials are disabled to avoid a shared password with broad registry access. Anonymous pulls remain disabled so readers must authenticate.

Public network access means the registry endpoint is reachable through a public network. It does not mean images are anonymous. Private network access uses additional network controls, such as a private endpoint. This Basic lab design does not implement a private endpoint. See [ACR authentication](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-authentication) and [anonymous pull access](https://learn.microsoft.com/en-us/azure/container-registry/anonymous-pull-access).

```mermaid
flowchart LR
    source[Local backend source] --> build[Docker AMD64 build]
    developer[Developer] --> entra[Microsoft Entra sign-in]
    entra -->|Authenticated and authorized access| acr[ACR Basic]
    build --> tag[Tag image 0.1.0]
    tag -->|docker push: upload layers and manifest| acr
```

## Reproduction procedure

Use the same registry name in all commands. Replace `<globally-unique-registry-name>` and `<registry-name>` with that name. These placeholders do not identify the original registry.

### 1. Check name availability

```bash
az acr check-name \
  --name <globally-unique-registry-name> \
  -o table
```

`--name` selects the proposed name. The expected `NameAvailable` value is `True`. Choose another valid name if it is unavailable.

### 2. Register the resource provider

```bash
az provider register \
  --namespace Microsoft.ContainerRegistry \
  --wait
```

`--namespace` selects the service provider. `--wait` waits for registration.

```bash
az provider show \
  --namespace Microsoft.ContainerRegistry \
  --query registrationState \
  -o tsv
```

Expected result: `Registered`. `-o tsv` emits the selected value without JSON quotes.

### 3. Create the registry

```bash
az acr create \
  --resource-group rg-cloudlab-dev \
  --name <globally-unique-registry-name> \
  --location canadacentral \
  --sku Basic \
  --admin-enabled false
```

`--resource-group` sets the resource scope. `--location` sets the region. `--sku` selects the service tier. `--admin-enabled false` disables the shared administrator account.

### 4. Verify the registry

```bash
az acr show \
  --name <registry-name> \
  --query "{Name:name,LoginServer:loginServer,Sku:sku.name,AdminEnabled:adminUserEnabled,State:provisioningState}" \
  -o table
```

Expected fields are `Basic`, `False`, and `Succeeded` for tier, administrator access, and state. The actual login server comes from Azure. Do not construct it from an assumed suffix.

Check the access settings separately:

```bash
az acr show \
  --name <registry-name> \
  --query "{AnonymousPull:anonymousPullEnabled,PublicNetwork:publicNetworkAccess}" \
  -o table
```

For this design, expect anonymous pull to be disabled and public network access to be enabled. If a field is absent, inspect that setting privately in the portal. Do not treat missing output as proof of a security control.

### 5. Start Docker Desktop

```bash
open -a Docker
```

Wait until Docker Desktop is ready.

```bash
docker info
```

Expect server details without a daemon connection error. Review this output privately.

### 6. Authenticate with ACR

```bash
az acr login --name <registry-name>
```

The CLI uses the signed-in Azure identity and Docker client. Expected success text is `Login Succeeded`. This authenticates the local client. It does not configure the Container App identity. Chapter 04 documents that separate setup.

### 7. Retrieve the login server

```bash
LOGIN_SERVER=$(az acr show \
  --name <registry-name> \
  --query loginServer \
  -o tsv)
```

This stores the endpoint in a shell variable. Keep subsequent commands in the same shell session. The command normally prints no output.

### 8. Tag the local image

```bash
docker tag cloud-asset-tracker:local \
  "$LOGIN_SERVER/cloud-asset-tracker:0.1.0"
```

This adds a registry-qualified reference. It does not rebuild or upload the image. Success normally produces no output.

### 9. Push the image

```bash
docker push \
  "$LOGIN_SERVER/cloud-asset-tracker:0.1.0"
```

Docker uploads missing layers and the image manifest. Expect progress and a final `sha256:` digest. Keep the actual digest with private release evidence. Do not interpret a local image ID as the remote manifest digest.

### 10. Verify the remote repository

```bash
az acr repository list \
  --name <registry-name> \
  -o table
```

Expect `cloud-asset-tracker` in the list.

### 11. Verify the image tag

```bash
az acr repository show-tags \
  --name <registry-name> \
  --repository cloud-asset-tracker \
  -o table
```

Expect `0.1.0`. `--repository` selects the image repository within the registry.

Optional digest verification:

```bash
az acr repository show \
  --name <registry-name> \
  --image cloud-asset-tracker:0.1.0 \
  --query digest \
  -o tsv
```

Compare the returned digest with the push result. This additional check is recommended. The task record does not confirm that it was performed.

## Troubleshooting

### MissingSubscriptionRegistration

Encountered cause: the subscription had not registered `Microsoft.ContainerRegistry`.

1. Register that provider with `--wait`.
2. Verify the state is `Registered`.
3. Retry registry creation in the intended subscription.

### DOCKER_COMMAND_ERROR / Cannot connect to the Docker daemon

Encountered cause: Docker Desktop was not running on macOS.

1. Start Docker Desktop with `open -a Docker`.
2. Verify the daemon with `docker info`.
3. Retry `az acr login`.

### Other faults

| Symptom | Action |
| --- | --- |
| Name unavailable | Select another globally unique name |
| Push denied | Check the signed-in account, registry permission mode, role, and scope |
| New role does not work immediately | Allow for role propagation; authenticate again |
| Registry not found | Verify the registry name and active subscription |
| Local image not found | Complete the Chapter 02 build before tagging |

Do not enable administrator access to bypass a role configuration fault.

## Security and cost

Keep shared administrator and anonymous access disabled. Keep Docker credential storage private. Do not publish tokens or authentication output. Image push access and infrastructure management access are separate permissions.

ACR Basic incurs recurring charges while the registry exists, even when no images are pushed or pulled. Storage and network usage can affect cost. Check [official ACR pricing](https://azure.microsoft.com/en-us/pricing/details/container-registry/). Do not treat an example price as a guaranteed bill.

Review unused image versions and registry lifetime. Confirm retention needs before deletion. Budget alerts do not stop this service.

## Completion checklist

- [ ] The registry name is valid and available.
- [ ] The provider reports `Registered`.
- [ ] Registry provisioning reports `Succeeded`.
- [ ] The tier is Basic.
- [ ] Shared administrator access and anonymous pulls are disabled.
- [ ] Docker daemon verification succeeds.
- [ ] ACR login succeeds.
- [ ] The image push succeeds.
- [ ] The repository and `0.1.0` tag appear remotely.
- [ ] The optional digest check matches the push result.

## Official references

- [Azure CLI ACR commands](https://learn.microsoft.com/en-us/cli/azure/acr)
- [Push and pull images](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-get-started-docker-cli)
- [Troubleshoot authentication](https://learn.microsoft.com/en-us/troubleshoot/azure/azure-container-registry/acr-authentication-errors)
