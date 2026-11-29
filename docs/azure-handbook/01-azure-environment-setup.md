# 01 — Azure environment setup

[Handbook index](README.md) · [Next: Docker](02-docker-containerization.md)

## Objective and status

Prepare an Azure subscription for the development lab. Use Canada Central for the resource group.

The task record treats environment setup as complete. This chapter gives reproduction instructions. Budget configuration is an additional recommendation. No budget completion evidence was supplied.

## Prerequisites

Use a supported macOS release with Homebrew installed. Use an Azure account with access to an active subscription. Resource creation and provider registration require suitable subscription permissions.

## Identity and resource structure

Microsoft Entra ID is the identity service. A tenant is an organization's identity directory. A subscription is a billing and resource boundary. A subscription trusts a tenant for identity.

A resource group holds related Azure resources. It supports access control and lifecycle management. Its location stores group metadata. Individual resources still have their own locations.

Azure role-based access control (RBAC) assigns permissions at a scope. Permission to sign in does not imply permission to create resources. Use the smallest required scope.

## Procedure

### 1. Install the Azure command-line interface

```bash
brew install azure-cli
```

Homebrew installs Azure CLI. Installation changes the local machine.

```bash
az version
```

Verify that the output contains an `azure-cli` version. Record the actual version privately when reproducing the lab.

### 2. Authenticate

```bash
az login
```

Complete the browser sign-in. Follow any multifactor authentication request. Do not publish the resulting account list.

### 3. List subscriptions

```bash
az account list -o table
```

`-o table` selects readable table output. Find the intended subscription. Actual output can contain private identifiers.

### 4. Select the subscription

```bash
az account set --subscription "<subscription-id>"
```

`--subscription` sets the active subscription for later commands. Successful selection normally produces no output.

### 5. Verify the selection

```bash
az account show --query "{Name:name,State:state}" -o table
```

`--query` selects fields with a JMESPath expression. Compare the name with the intended lab subscription. The expected state is `Enabled`.

Sanitized example:

```text
Name                 State
-------------------  -------
LearningSubscription Enabled
```

### 6. Create the resource group

```bash
az group create \
  --name rg-cloudlab-dev \
  --location canadacentral
```

`--name` sets the reusable lab name. `--location` sets the metadata region. Group related lab resources here to simplify review and cleanup.

### 7. Verify the resource group

```bash
az group show \
  --name rg-cloudlab-dev \
  --query "{Name:name,Location:location}" \
  -o table
```

Expected values:

```text
Name             Location
---------------  -------------
rg-cloudlab-dev   canadacentral
```

## Resource providers

A resource provider exposes an Azure service to a subscription. Registration applies to the subscription, not to one resource group. Register only the required providers. Registration can take time.

Chapter 03 registers `Microsoft.ContainerRegistry`. Chapter 04 registers the Container Apps dependencies. `--namespace` selects the provider. `--wait` waits for registration to finish. Verify `Registered` before retrying a failed creation.

## Recommended: budgets and alerts

1. Open **Cost Management + Billing** in the Azure portal.
2. Select the intended subscription scope.
3. Open **Cost Management > Budgets**.
4. Select **Add**.
5. Set a descriptive budget name.
6. Set a monthly reset period.
7. Set an amount in the displayed billing currency.
8. Set the start date and expiration date.
9. Add actual-cost alerts, such as 50%, 80%, and 100%.
10. Add a forecast alert if the account supports it.
11. Set private notification recipients.
12. Save the budget.
13. Reopen the budget to verify its scope, amount, dates, and alerts.

These thresholds are suggestions. Choose an amount that matches the lab allowance. A subscription budget covers more resources than a group budget. Check the scope before saving.

Budget alerts do not stop resources or prevent charges. Cost data and alert evaluation have delays. Review spending separately. See [Microsoft's budget procedure](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-acm-create-budgets).

## Troubleshooting

| Symptom | Action |
| --- | --- |
| `az` is not found | Verify the Homebrew installation and shell search path |
| Subscription is missing | Check the signed-in tenant and account access |
| Authorization failure | Ask the subscription administrator for the required scoped permissions |
| Wrong active subscription | Repeat selection and verification before resource changes |
| Provider is not registered | Follow the registration procedure in the relevant chapter |
| Budget options are unavailable | Check billing scope, account support, and Cost Management permissions |

## Security and cost

Keep account output private. Do not put tenant IDs, subscription IDs, or email addresses in the repository. Use interactive authentication for this personal workflow.

Resource groups do not impose a spending limit. Resources in the group can incur charges. Do not delete a group without checking all its resources and stored data.

## Completion checklist

- [ ] Azure CLI reports its version.
- [ ] Sign-in succeeds.
- [ ] The intended subscription is active and enabled.
- [ ] The resource group reports `canadacentral`.
- [ ] Required providers report `Registered`.
- [ ] Recommended budget settings are saved and reviewed.

These boxes are reproduction checks. They do not record a new infrastructure verification.

## Official references

- [Install Azure CLI on macOS](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli-macos)
- [Manage subscriptions with Azure CLI](https://learn.microsoft.com/en-us/cli/azure/manage-azure-subscriptions-azure-cli)
- [Azure resource groups](https://learn.microsoft.com/en-us/azure/azure-resource-manager/management/manage-resource-groups-portal)
- [Resource providers and types](https://learn.microsoft.com/en-us/azure/azure-resource-manager/management/resource-providers-and-types)
- [Azure RBAC overview](https://learn.microsoft.com/en-us/azure/role-based-access-control/overview)
