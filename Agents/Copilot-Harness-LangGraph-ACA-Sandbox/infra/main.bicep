// Every Azure resource of the sample: a Microsoft Foundry resource with the two model deployments, an Azure Container
// Apps sandbox group with a system-assigned managed identity, and two role assignments. infra/up.ps1 deploys this
// file, then creates the sandbox in the group and installs the application through the sandbox data plane.

@description('Region of every resource. Azure Container Apps Sandboxes and both models must be offered there.')
param location string = resourceGroup().location

@description('Prefix of the resource names: 3 to 10 lowercase letters and digits.')
@minLength(3)
@maxLength(10)
param namePrefix string = 'harnesssbx'

@description('Model the Copilot harness calls (Global Standard deployment).')
param harnessModel string = 'gpt-5.5'
param harnessModelVersion string = '2026-04-24'
@description('Thousands of tokens per minute for the harness model; one harness turn sends tens of thousands of input tokens.')
param harnessCapacity int = 200

@description('Model the LangGraph agent calls (Global Standard deployment).')
param agentModel string = 'gpt-4.1-mini'
param agentModelVersion string = '2025-04-14'
param agentCapacity int = 20

@description('Object ID of the account that runs up.ps1; it gets the data-plane role on the sandbox group to create and operate the sandbox.')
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

// The group that holds the sandbox. Its managed identity is what code inside a sandbox signs in as.
resource sandboxGroup 'Microsoft.App/sandboxGroups@2026-07-01' = {
  name: groupName
  location: location
  identity: { type: 'SystemAssigned' }
  properties: {}
}

// The harness and the LangGraph agent call the two model deployments as the sandbox group's identity.
resource groupCallsModels 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: ai
  name: guid(ai.id, sandboxGroup.id, foundryUserRole)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', foundryUserRole)
    principalId: sandboxGroup.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

// The deploying account creates the sandbox, uploads files, runs commands and sets the egress policy.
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
output sandboxGroupPrincipalId string = sandboxGroup.identity.principalId
output harnessModel string = harnessModel
output agentModel string = agentModel
