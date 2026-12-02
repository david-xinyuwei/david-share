// Every Azure resource of the sample: a Microsoft Foundry resource with the two model deployments, an Azure Container
// Apps sandbox group, and two role assignments for the account that deploys it. infra/up.ps1 deploys this file, then
// creates the sandbox in the group and locks its egress through the sandbox data plane. Nothing is installed in the
// sandbox: the LangGraph agent and the Copilot harness run on your machine and call their models with your sign-in,
// and only the harness's shell commands run in the sandbox.

@description('Region of every resource. Azure Container Apps Sandboxes and both models must be offered there.')
param location string = resourceGroup().location

@description('Prefix of the resource names: 3 to 10 lowercase letters and digits.')
@minLength(3)
@maxLength(10)
param namePrefix string = 'harnesssbx'

@description('Model the Copilot harness calls (Global Standard deployment).')
param harnessModel string = 'gpt-5.5'
param harnessModelVersion string = '2026-04-24'
@description('Thousands of tokens per minute for the harness model. The capability tests of tools/caps.ps1 send the most tokens.')
param harnessCapacity int = 200

@description('Model the LangGraph agent calls (Global Standard deployment).')
param agentModel string = 'gpt-4.1-mini'
param agentModelVersion string = '2025-04-14'
param agentCapacity int = 20

@description('Object ID of the account that runs up.ps1. It gets the data-plane role on the sandbox group to create and operate the sandbox, and Foundry User on the Foundry resource for the LangGraph agent and the Copilot harness, which run with this sign-in.')
param deployerPrincipalId string

@allowed([ 'User', 'ServicePrincipal' ])
param deployerPrincipalType string = 'User'

var suffix = take(uniqueString(resourceGroup().id, namePrefix), 6)
var aiName = '${namePrefix}-ai-${suffix}'
var groupName = '${namePrefix}-sandboxes'

var foundryUserRole = '53ca6127-db72-4b80-b1b0-d745d6d5456d' // built-in role definition: Foundry User
var sandboxDataOwnerRole = 'c24cf47c-5077-412d-a19c-45202126392c' // built-in role definition: Container Apps SandboxGroup Data Owner

resource ai 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: aiName
  location: location
  kind: 'AIServices'
  sku: { name: 'S0' }
  identity: { type: 'SystemAssigned' }
  properties: {
    customSubDomainName: aiName
    allowProjectManagement: true
    publicNetworkAccess: 'Enabled'
    disableLocalAuth: true // no keys: every caller signs in with Microsoft Entra ID
  }
}

// The Foundry resource accepts one operation at a time (RequestConflict otherwise): one deployment after the other.
resource harnessDeployment 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = {
  parent: ai
  name: harnessModel
  sku: { name: 'GlobalStandard', capacity: harnessCapacity }
  properties: {
    model: { format: 'OpenAI', name: harnessModel, version: harnessModelVersion }
  }
}

resource agentDeployment 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = {
  parent: ai
  name: agentModel
  sku: { name: 'GlobalStandard', capacity: agentCapacity }
  properties: {
    model: { format: 'OpenAI', name: agentModel, version: agentModelVersion }
  }
  dependsOn: [ harnessDeployment ]
}

// The group that holds the sandbox. Code in the sandbox calls no Azure service, so the group has no managed identity.
resource sandboxGroup 'Microsoft.App/sandboxGroups@2026-07-01' = {
  name: groupName
  location: location
  properties: {}
}

// The LangGraph agent and the Copilot harness run on your machine with the deploying account's sign-in and call their
// model deployments.
resource deployerCallsModels 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: ai
  name: guid(ai.id, deployerPrincipalId, foundryUserRole)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', foundryUserRole)
    principalId: deployerPrincipalId
    principalType: deployerPrincipalType
  }
}

// The deploying account creates the sandbox, sets its egress policy, runs the harness's commands in it and reads the
// files the harness wrote.
resource deployerOperatesSandboxes 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: sandboxGroup
  name: guid(sandboxGroup.id, deployerPrincipalId, sandboxDataOwnerRole)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', sandboxDataOwnerRole)
    principalId: deployerPrincipalId
    principalType: deployerPrincipalType
  }
}

output aiName string = ai.name
output foundryEndpoint string = 'https://${aiName}.openai.azure.com'
output sandboxGroup string = sandboxGroup.name
output harnessModel string = harnessModel
output agentModel string = agentModel
