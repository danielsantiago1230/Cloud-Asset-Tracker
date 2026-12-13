# 05 — Terraform Infrastructure as Code

[Handbook index](README.md) · [Previous: Container Apps](04-azure-container-apps.md)

## Objective and status

**Milestone 6: COMPLETE WITH LIMITATIONS, per the project task record.** Terraform adopted six existing Azure resources. Local state migrated to Azure Blob Storage. A later reviewed apply updated the ingress IP restriction and restored application access. Outputs are persisted in remote state. The final reported plan has no changes. Azure DevOps continuous integration and continuous delivery (CI/CD) is the next milestone.

The task record reports successful validation, migration, an ingress update, restored access, output persistence, and a final plan with no changes. The latest results come from the user's verification report. This documentation session inspected public configuration and Git metadata only. It did not inspect Azure, read state or private inputs, or repeat the reported checks. Troubleshooting below describes configuration evidence and the supplied record. It does not reconstruct exact error messages.

All commands are reproduction instructions, not commands executed for this update. Run shell commands from the repository root unless stated otherwise. Replace angle-bracket placeholders before use. Fictional resource names and `192.0.2.1/32` are documentation examples. Do not use that reserved address as a real access rule. Keep actual identifiers and command output private. Provisioning can create charges.

## A. Terraform fundamentals

Infrastructure as Code (IaC) describes infrastructure in versioned files. Terraform uses declarative configuration: the files describe the desired result. They do not specify each Azure API operation.

Terraform Core reads configuration, builds a dependency graph, and manages state. Providers implement service-specific resource operations. The AzureRM provider communicates with Azure Resource Manager. References such as `azurerm_resource_group.main.name` create dependencies. The explicit `depends_on` in this project also orders the app after the ACR pull role assignment. Role propagation can still take time.

State maps Terraform resource addresses to actual Azure resources. Terraform compares configuration, state, and refreshed infrastructure to produce a plan. Drift means that infrastructure changed outside the configuration. Review drift before accepting changes. A plan can propose replacement or deletion even after a successful import.

| Command | Purpose and expected result |
| --- | --- |
| `terraform init` | Initialize the backend and install selected providers |
| `terraform validate` | Check configuration syntax and internal consistency; it does not prove deployment success |
| `terraform fmt -check` | Check canonical formatting without rewriting files |
| `terraform plan` | Refresh managed resources and propose changes; review before any apply |
| `terraform apply` | Execute reviewed changes and update state; used for the recorded ingress update |
| `terraform import ADDRESS ID` | Map an existing object to a declared resource address |

Local state normally resides in `terraform.tfstate`. It requires local protection and coordination. Remote state resides in a shared backend. The AzureRM backend uses blob leases for locking. Remote storage improves coordination and recovery, but access to state still requires strict control.

## B. Installation and authentication

For macOS, install Terraform with Homebrew. These commands install software; they are not part of this documentation validation.

```bash
brew tap hashicorp/tap
brew install hashicorp/tap/terraform
terraform version
```

Expect a version within `>= 1.10.0, < 2.0.0`, as required by `infra/versions.tf`. See the [installation instructions](https://developer.hashicorp.com/terraform/install).

Authenticate interactively and select the subscription:

```bash
az login --output none
az account set --subscription '<subscription-id>'
export ARM_SUBSCRIPTION_ID="$(az account show --query id --output tsv)"
```

Stop if subscription selection or lookup fails. Verify the intended account privately. AzureRM 4.x needs a subscription ID for resource operations. Local development uses the signed-in Azure CLI user. This avoids creating and storing a service principal client secret. It does not remove the need for role-based access control (RBAC). Automated pipelines need a separate identity design.

`providers.tf` contains `features {}` and `resource_provider_registrations = "none"`. The provider therefore does not register Azure resource providers automatically. An authorized operator must register the required namespaces:

```bash
for namespace in Microsoft.ContainerRegistry Microsoft.ManagedIdentity Microsoft.App; do
  az provider register --namespace "$namespace" --wait --output none
done
```

Expected result: each namespace reaches `Registered`. Registration can require subscription-level permission. Register `Microsoft.Storage` separately for the backend, as described below.

`versions.tf` permits AzureRM `~> 4.0`: version 4.x, below 5.0. The committed dependency lock file should select one provider version and its checksums. The inspected file selects `4.81.0`. Commit `.terraform.lock.hcl`. Review intentional provider upgrades and resulting plans. Do not edit its checksums manually.

## C. Directory structure and file ownership

The application configuration is in `infra/`:

```text
infra/
├── main.tf
├── versions.tf
├── providers.tf
├── variables.tf
├── outputs.tf
├── backend.tf
├── terraform.tfvars.example
├── backend.tfvars.example
└── .terraform.lock.hcl
```

| File | Responsibility |
| --- | --- |
| `main.tf` | Six application resources, dynamic references, ingress, scaling, and lifecycle rules |
| `versions.tf` | Terraform Core and AzureRM version constraints |
| `providers.tf` | AzureRM provider features and manual registration policy |
| `variables.tf` | Typed inputs; `allowed_ip_address` has sensitive display metadata |
| `outputs.tf` | Resource group, registry login server, app name, and HTTPS URL outputs |
| `backend.tf` | Partial AzureRM backend with CLI and Entra ID authentication |
| `terraform.tfvars.example` | Sanitized application input example |
| `backend.tfvars.example` | Sanitized backend location example |
| `.terraform.lock.hcl` | Selected provider version and package checksums |

Commit these public files after review. During the initial documentation review, `infra/` was untracked. That observation describes the earlier review, not its current Git status. Keep real `terraform.tfvars`, `backend.tfvars`, other private variable files, and backend configuration files out of Git. Keep `.terraform/`, state, backups, crash logs, and saved plans private. An ignore rule does not remove an already tracked file.

## D. Import existing Azure infrastructure

Import creates state mappings. It does not recreate the existing resources or automatically write matching resource definitions. The six definitions already exist in `main.tf`. Do not import an object already mapped to another address or state.

The following is an illustrative adoption workflow for an authorized operator. It is not a repeat operation for this migrated deployment. Use the original local backend during initial adoption, or the approved initialized remote backend for a new adoption. Initialize that backend before importing. Configure the application variables first. Replace each ID with the privately verified resource ID. Preserve the spelling returned by Azure unless a documented normalization is required.

```bash
cd infra
terraform import azurerm_resource_group.main '/subscriptions/<subscription-id>/resourceGroups/<application-resource-group>'
terraform plan
terraform import azurerm_container_registry.main '/subscriptions/<subscription-id>/resourceGroups/<application-resource-group>/providers/Microsoft.ContainerRegistry/registries/<registry-name>'
terraform plan
terraform import azurerm_user_assigned_identity.main '/subscriptions/<subscription-id>/resourceGroups/<application-resource-group>/providers/Microsoft.ManagedIdentity/userAssignedIdentities/<identity-name>'
terraform plan
terraform import azurerm_role_assignment.acr_pull '/subscriptions/<subscription-id>/resourceGroups/<application-resource-group>/providers/Microsoft.ContainerRegistry/registries/<registry-name>/providers/Microsoft.Authorization/roleAssignments/<role-assignment-id>'
terraform plan
terraform import azurerm_container_app_environment.main '/subscriptions/<subscription-id>/resourceGroups/<application-resource-group>/providers/Microsoft.App/managedEnvironments/<environment-name>'
terraform plan
terraform import azurerm_container_app.main '/subscriptions/<subscription-id>/resourceGroups/<application-resource-group>/providers/Microsoft.App/containerApps/<app-name>'
terraform plan
```

After each import, confirm that the intended address maps to the intended object. Review the plan before continuing. Resources not yet imported can appear as proposed additions. Do not apply that intermediate plan. Investigate unexpected replacements, deletions, or configuration changes. Role assignments use their assignment resource ID, not a role definition ID or principal ID.

## E. Troubleshooting the adoption

The task identifies these implementation issues. The current configuration supports the resolutions below. Individual intermediate failures and fixes were not independently retested during this update.

| Issue and cause | Resolution represented in the configuration | Verification and evidence limit |
| --- | --- | --- |
| Resource ID capitalization differed in `resourceGroups` and `containerApps`; provider parsing or comparison can treat different representations differently | Use the provider-accepted import ID form; retain canonical segments in reusable commands | Review the mapped address and subsequent plan. The exact failing IDs were not supplied and are not reproduced |
| Environment validation involved zone redundancy and infrastructure subnet configuration; these settings have related requirements | The current environment omits zone redundancy and the infrastructure subnet; it declares the Consumption profile | Configuration inspection confirms omission. The record reports final validation passed; no isolated validation transcript was supplied |
| Container App workload profile did not match the environment profile | Set app `workload_profile_name = "Consumption"`; declare the same environment profile | Both settings are present. Review the plan for profile changes |
| Maximum inactive revisions differed from the imported setting | Set `max_inactive_revisions = 100` | Present in `main.tf`; confirm no revision-count change remains in the plan |
| Registry managed identity resource ID capitalization caused a comparison difference | Replace the literal `resourceGroups` segment with `resourcegroups` in the registry identity reference | The literal replacement is present. The earlier plan had only the IP sensitivity difference; the latest reported plan has no changes |
| IP restriction sensitivity metadata differed although the IP value stayed unchanged | Retain `sensitive = true` on `allowed_ip_address`; preserve the earlier difference as adoption history | The earlier plan proposed one in-place change. A later reviewed apply updated the allowed IP and persisted outputs. The latest reported plan has no changes |

The registry identity expression in `main.tf` is:

```hcl
identity = replace(
  azurerm_user_assigned_identity.main.id,
  "resourceGroups",
  "resourcegroups"
)
```

Terraform treats a slash-delimited search pattern in `replace()` as a regular expression. A pattern such as `"/resourceGroups/"` treats the outer slashes as delimiters, not literal path characters. This project uses a plain substring replacement. It retains the path separators and changes only the named segment. Do not lowercase the entire resource ID without a specific reason. See the [replace function](https://developer.hashicorp.com/terraform/language/functions/replace).

## F. Parameterization

Variables separate reusable configuration from environment values. `variables.tf` declares names, types, descriptions, and selected defaults. `terraform.tfvars.example` supplies fictional names, an image tag, and a reserved IP address. Use separate private values for each environment.

For a fresh local setup, copy examples only when the private files do not already exist:

```bash
cd infra
umask 077
cp -n terraform.tfvars.example terraform.tfvars
cp -n backend.tfvars.example backend.tfvars
chmod 600 terraform.tfvars backend.tfvars
```

Edit the private files locally. `backend.tfvars` is passed explicitly to backend initialization; it is not an application variable file. Never use `-var-file=backend.tfvars`.

An alternative to an application variable file is a process environment variable:

```bash
export TF_VAR_image_tag='0.1.0'
export TF_VAR_allowed_ip_address='192.0.2.1/32'
```

These are illustrative values. Terraform reads `TF_VAR_` variables as input values. A value in an automatically loaded variable file can override an environment value. Remove temporary values after use. Avoid entering secrets directly into shell history.

`sensitive = true` suppresses normal display of the IP input. It does not encrypt storage. The four outputs expose deployment metadata, including an actual hostname when evaluated. Keep real output values private. Dynamic resource references derive resource group names, identity IDs, registry endpoints, and the image path. They avoid repeated hard-coded infrastructure identifiers.

### Update access when the developer's public IPv4 address changes

A changed public egress address can prevent the developer from reaching the app. Update the existing allow rule through Terraform. Keep its single-address `/32` scope. Do not remove the restriction to restore access.

This procedure assumes the correct Azure CLI session, subscription, and initialized remote backend. It describes a future authorized operation. None of these infrastructure commands were executed for this documentation update.

1. Determine the current public IPv4 egress address through a trusted private method. Account for the VPN or proxy used to reach the app.
2. From the repository root, enter the Terraform directory:

   ```bash
   cd infra
   ```

3. Check input precedence privately. Remove only the `allowed_ip_address` assignment from any private variable file that would override the environment value. Keep other required inputs. Do not edit resource definitions. CLI `-var` and `-var-file` arguments can also override the environment value. See [Terraform input precedence](https://developer.hashicorp.com/terraform/language/values/variables#variable-definition-precedence).
4. Set the address for this shell. This example uses a reserved documentation address. Replace it privately before use:

   ```bash
   export TF_VAR_allowed_ip_address='192.0.2.1/32'
   ```

5. Review the proposed update:

   ```bash
   terraform plan
   ```

   Expect the intended ingress restriction update. Stop for unexpected additions, replacements, deletions, or unrelated changes. The sensitive input can hide the address in normal plan output. Verify the selected value privately.

6. Apply the update with the same inputs:

   ```bash
   terraform apply
   ```

   This command generates a new plan and asks for confirmation. Review that plan again. Accept only the intended change. Do not use automatic approval. Stop if the apply fails.

7. Check application access from the new permitted address. Use the private HTTPS endpoint and the API checks in [Chapter 04](04-azure-container-apps.md#successful-api-and-persistence-checks). Keep the hostname and responses private.
8. Run a final plan with the same inputs:

   ```bash
   terraform plan
   ```

   Expected result: `No changes. Your infrastructure matches the configuration.`

9. Remove the temporary environment value when the session ends:

   ```bash
   unset TF_VAR_allowed_ip_address
   ```

   Set the current value again before the next plan or apply. State records the applied resource value; it does not replace the required configuration input. Do not restore an obsolete value in a private variable file.

Terraform automatically writes updated state to the configured remote backend after infrastructure changes. It also persists outputs during a successful apply. Do not upload or edit the state blob manually.

## G. Terraform state security

State can contain plaintext secret values. Existing Container App secrets were imported into state, per the task record. Sensitive variable metadata does not encrypt values. `ignore_changes = [secret]` suppresses planned updates to that field; it does not prevent the provider from storing secret values in state. See [sensitive data in state](https://developer.hashicorp.com/terraform/language/state/sensitive-data).

The current secret lifecycle is temporarily managed outside Terraform. The app references the `database-url` secret, but configuration does not declare its value. This configuration cannot independently provision a fully functional application from scratch. A separate approved step must configure the database secret.

Restrict local state and backup permissions to the owner, for example with `chmod 600` on known files that exist. Restrict the containing directory. Never commit state, backups, or saved plans. Plans can also contain secret values. Do not use `terraform show -json` or `terraform state pull` in shared logs.

Azure Key Vault integration and database credential rotation remain future work. Historical blob versions and local backups may retain old credentials. Rotation reduces the usefulness of retained credentials; it does not remove the retained data.

## H. Remote state architecture

The backend uses a dedicated resource group, storage account, and private blob container. Entra ID authorizes blob access. Shared key authentication is disabled.

```mermaid
flowchart LR
    workstation[Developer workstation] --> cli[Terraform CLI]
    cli --> entra[Microsoft Entra ID authentication]
    subgraph backend[Dedicated state resource group]
        account[StorageV2 account]
        container[Private blob container]
        state[(Remote Terraform state)]
        account --> container --> state
    end
    entra -->|Authorized blob access| container
    cli -->|Read and lock state| state
    subgraph application[Separate application resource group]
        resources[Existing RG, ACR, identity, AcrPull, environment, app]
    end
    cli -->|AzureRM resource management| resources
```

The application resource group is itself one of the six managed resources. Backend resources are provisioned separately. They must survive application changes and deletion. Making the application state responsible for its own storage would create a recovery dependency. Backend creation and recovery need a separate lifecycle and runbook.

## I. Remote backend provisioning

These Azure CLI instructions describe the selected architecture. They were not executed during this update. Run them only for an approved new backend. Select the correct subscription first. Use a principal that can create storage resources and assign roles.

Set private target values. The resource names below are fictional. Storage account names must be globally unique, use lowercase letters and digits, and contain 3–24 characters.

```bash
STATE_RG='rg-example-state-dev'
STATE_ACCOUNT='stexampletfstate123'
STATE_CONTAINER='tfstate'
STATE_KEY='example-dev.terraform.tfstate'
STATE_LOCATION='canadacentral'
az provider register --namespace Microsoft.Storage --wait --output none
az group create --name "$STATE_RG" --location "$STATE_LOCATION" --output none
az storage account check-name --name "$STATE_ACCOUNT" --query nameAvailable --output tsv
```

Expect `true` from the name check. If false, choose a different name before continuing.

Create a general-purpose v2 account with locally redundant storage (LRS), the Hot tier, HTTPS-only access, and TLS 1.2 or later:

```bash
az storage account create \
  --name "$STATE_ACCOUNT" --resource-group "$STATE_RG" \
  --location "$STATE_LOCATION" --kind StorageV2 --sku Standard_LRS \
  --access-tier Hot --https-only true --min-tls-version TLS1_2 \
  --allow-blob-public-access false --allow-shared-key-access false \
  --public-network-access Enabled --output none
```

Capture the account scope and signed-in user's directory object ID without printing them. This workflow assumes an interactive user, not a service principal:

```bash
STATE_ACCOUNT_ID="$(az storage account show --name "$STATE_ACCOUNT" --resource-group "$STATE_RG" --query id --output tsv)"
STATE_OPERATOR_ID="$(az ad signed-in-user show --query id --output tsv)"
```

Stop on lookup errors or empty values. Grant blob access:

```bash
az role assignment create \
  --assignee-object-id "$STATE_OPERATOR_ID" --assignee-principal-type User \
  --role 'Storage Blob Data Contributor' --scope "$STATE_ACCOUNT_ID" --output none
```

Resource creation and settings use control-plane permissions. Reading state, writing blobs, and acquiring leases use data-plane permissions. A general Contributor role does not itself grant blob data access. Role assignment needs separate authorization. Allow time for RBAC propagation; do not enable shared keys to bypass a delay.

Create the private container through Entra ID:

```bash
az storage container create --name "$STATE_CONTAINER" \
  --account-name "$STATE_ACCOUNT" --auth-mode login \
  --public-access off --output none
```

Enable recovery controls:

```bash
az storage account blob-service-properties update \
  --account-name "$STATE_ACCOUNT" --resource-group "$STATE_RG" \
  --enable-versioning true \
  --enable-delete-retention true --delete-retention-days 7 \
  --enable-container-delete-retention true --container-delete-retention-days 7 \
  --output none
```

Expect versioning and both seven-day retention policies to be enabled. See the [blob service properties CLI reference](https://learn.microsoft.com/en-us/cli/azure/storage/account/blob-service-properties).

Public network access permits requests to the public service endpoint. It does not permit anonymous data access. The container is private, anonymous blob access is disabled, and callers need Entra ID permissions. This design avoids private endpoint charges and additional private DNS and network setup. It leaves the service reachable over the public network. A private endpoint and restricted network access remain options for a stricter design.

## J. State migration

`backend.tf` contains this partial configuration:

```hcl
terraform {
  backend "azurerm" {
    use_azuread_auth = true
    use_cli          = true
  }
}
```

Partial configuration leaves deployment-specific backend coordinates outside source control. Backend blocks cannot use normal Terraform input variables. Copy and privately edit `backend.tfvars.example`. Do not place passwords, access keys, or tokens in it. Backend configuration is cached under `.terraform/` and can be included in saved plans. See the [AzureRM backend reference](https://developer.hashicorp.com/terraform/language/backend/azurerm).

Before migration, stop other writers. Confirm the source state and intended subscription privately. Keep a restricted recovery copy under the approved local backup procedure. Do not print state contents.

Check whether the destination already contains a blob:

```bash
az storage blob exists --account-name "$STATE_ACCOUNT" \
  --container-name "$STATE_CONTAINER" --name "$STATE_KEY" \
  --auth-mode login --query exists --output tsv
```

Expect `false` for a new destination. If true, stop and determine its ownership and history. Do not overwrite an existing state blindly. A lookup error does not mean the destination is empty.

From `infra/`, migrate the initialized local backend:

```bash
terraform init -migrate-state -backend-config=backend.tfvars
```

Review the source and destination in the confirmation prompt. Accept only when they match the intended migration. Do not use automatic confirmation. `-migrate-state` copies existing state to the new backend. `-reconfigure` discards the previous backend initialization settings and does not migrate state. It is not a substitute for migration. See the [init command reference](https://developer.hashicorp.com/terraform/cli/commands/init).

State migration changes the state storage location. It does not modify application infrastructure. Do not repeat migration for this completed deployment without a new approved migration plan.

## K. Verification and recorded results

The project task record reports:

| Check | Recorded result |
| --- | --- |
| Existing infrastructure | Six resources preserved |
| Configuration validation | Passed |
| Remote state | Blob created |
| Initial migration sizes | Original and migrated state sizes matched at migration |
| Ingress update | Allowed public IPv4 address supplied through `TF_VAR_allowed_ip_address`; plan reviewed before successful apply |
| Application access | Restored after the ingress restriction update |
| Outputs | Four Terraform outputs persisted in remote state |
| Later state size | Increased from 18,949 bytes to 20,830 bytes |
| Version inspection | Azure Blob Storage versioning verified; 16 blob versions observed at inspection |
| Final plan | No changes; infrastructure matches configuration |
| Normal state locking | Acquisition and release succeeded |
| Lease after operation | Returned to unlocked |
| Recovery | Blob versioning enabled; blob and container soft delete each set to seven days |

Matching sizes support transfer verification. They do not independently prove equal content or successful recovery. Normal locking was observed. Concurrent locking was not independently tested.

### Earlier adoption result

Before the ingress update, the reported plan was:

```text
Plan: 0 to add, 1 to change, 0 to destroy.
```

At that stage, the change concerned sensitivity metadata for an unchanged IP restriction value. Four new outputs awaited persistence, and no apply had yet been performed. These statements describe the earlier adoption stage only.

### Latest verified result

The user later supplied the current public IPv4 address through `TF_VAR_allowed_ip_address`. The user reviewed the plan, applied the Container App ingress restriction update, and restored application access. The successful apply persisted `resource_group_name`, `container_registry_login_server`, `container_app_name`, and `container_app_url` in remote state.

The final reported plan returned:

```text
No changes. Your infrastructure matches the configuration.
```

The earlier sensitivity difference and pending outputs are no longer current limitations. This result applies to the inputs and infrastructure checked at that time. It does not prove production readiness.

The remote state size increased from 18,949 bytes to 20,830 bytes. The user verified Blob Storage versioning and observed 16 blob versions at inspection. The count is a point-in-time observation, not a fixed expected value. The size increase alone does not identify each changed state field.

Terraform automatically updates remote state after infrastructure changes. Blob metadata writes, such as `Set Blob Metadata`, can also create versions without an infrastructure change. Metadata reads do not create versions. Therefore, 16 versions do not imply 16 applies or infrastructure changes. The exact cause of each observed version was not independently traced. See [Azure Blob versioning](https://learn.microsoft.com/en-us/azure/storage/blobs/versioning-overview).

The following checks are for a later authorized operator. They were not executed against Azure during this update. From the initialized `infra/` directory:

```bash
terraform validate
terraform fmt -check
terraform state list
```

Expect valid configuration, formatting success, and the six addresses listed in Section D. `state list` reveals resource addresses, not raw secret values. It still accesses remote state when that backend is active.

Inspect only blob metadata and selected settings:

```bash
az storage blob show --account-name "$STATE_ACCOUNT" \
  --container-name "$STATE_CONTAINER" --name "$STATE_KEY" \
  --auth-mode login \
  --query '{bytes:properties.contentLength,leaseStatus:properties.lease.status,leaseState:properties.lease.state}' --output json
az storage account blob-service-properties show \
  --account-name "$STATE_ACCOUNT" --resource-group "$STATE_RG" \
  --query '{versioning:isVersioningEnabled,blobRecovery:deleteRetentionPolicy,containerRecovery:containerDeleteRetentionPolicy}' --output json
```

After Terraform finishes, expect lease status `unlocked` and lease state `available`. Expect versioning `true` and both recovery policies enabled for seven days. For an initial migration check, compare the blob byte count with a privately recorded pre-migration source size. After later applies, expect the current state size to differ; it need not match the original migration size. If a protected original backup still exists, `wc -c < terraform.tfstate.backup` reads only its byte count. Do not compare against the now-empty source file. Do not download or print the blob for this check. These checks do not test a restore.

A later `terraform plan` with the same current inputs can check for drift and exercise normal locking. The latest recorded result has no changes. Keep its output private. Do not disable locking or apply merely to obtain a clean result.

## L. Local state cleanup

After successful migration, Terraform empties the original local state to mark the move and avoid two active copies. A zero-byte source alone does not prove remote migration succeeded.

First verify the initialized backend, remote blob metadata, six resource addresses, and recorded plan. Confirm that recovery controls are active. Only then remove redundant local state and backups under the approved retention procedure.

For the known default filenames, an illustrative removal command from `infra/` is:

```bash
rm -f -- terraform.tfstate terraform.tfstate.backup
```

Review the exact targets first. Do not use a broad wildcard. Other backups require individual review. This update did not inspect local state filenames or verify cleanup. It does not claim cleanup was completed.

Retain the initialized `.terraform/` directory for normal local use. It contains provider binaries and backend metadata, not the application's active remote infrastructure state. Backend metadata can still contain private coordinates or authentication settings, so keep the directory ignored. Deleting files does not guarantee secure erasure from disks, snapshots, or backups.

## M. Cost considerations

Azure charges for stored capacity and storage operations. State reads, writes, and lease operations can generate transactions. Versions and soft-deleted data consume additional storage. Small state and infrequent operations suit a low-cost learning environment, but the backend is not guaranteed to be free.

Standard LRS maintains local redundancy. Higher redundancy options can provide wider failure protection at additional cost. LRS does not provide the same regional recovery properties as geographic redundancy. The Hot tier fits regular state access without adding retrieval-tier complexity.

Seven-day soft delete is a recovery interval for deleted data. It does not automatically expire all previous blob versions after seven days. Add a reviewed lifecycle policy for old versions, while preserving required recovery history. Measure usage and consult [Azure Blob Storage pricing](https://azure.microsoft.com/en-us/pricing/details/storage/blobs/) before estimating costs. No exact pricing or measured cost is asserted here.

## N. Current limitations and future improvements

| Current condition | Planned improvement |
| --- | --- |
| Database credentials remain in state; historical versions may retain them | Integrate Azure Key Vault, rotate credentials, and review retained copies |
| Secret lifecycle is external; configuration cannot bootstrap the working database connection alone | Define an approved secret provisioning workflow and verify a clean deployment |
| Automatic blob version expiration is not configured | Add lifecycle management with tested recovery retention |
| Local development uses interactive Azure CLI authentication | Use Azure DevOps workload identity federation for CI/CD; avoid stored client secrets |
| Backend operator grant is account-scoped in this runbook | Give the pipeline container-scoped backend permissions; grant application deployment rights separately |
| One environment is documented | Separate environment inputs, backend keys or containers, and access boundaries; assess separate subscriptions |
| API has no authentication or authorization | Add application access control before broader use |
| Normal locking is observed; concurrent locking and restore are untested | Test contention and recovery in an isolated approved environment |

Terraform adoption and remote state migration are implemented per the task record. The items in the right column are planned work. This milestone does not establish production readiness.
