// Every Azure resource of the second way, where Microsoft Foundry hosts the harness: a Foundry resource with a project
// and the two model deployments, and your role on it. infra/foundry/up.ps1 deploys this file, then creates the harness
// agent in the project. There is no sandbox group: Foundry runs the harness's sandbox.

@description('Region of every resource. The Microsoft Copilot harness and both models must be offered there.')
param location string = resourceGroup().location

@description('Prefix of the resource names: 3 to 10 lowercase letters and digits.')
@minLength(3)
@maxLength(10)
param namePrefix string = 'harnessfdy'

@description('Name of the Foundry project that holds the harness agent.')
param projectName string = 'harness'

@description('Model of the harness agent (Global Standard deployment).')
param harnessModel string = 'gpt-5.5'
param harnessModelVersion string = '2026-04-24'
@description('Thousands of tokens per minute for the harness model; one harness response sends tens of thousands of input tokens.')
param harnessCapacity int = 200

@description('Model the LangGraph agent on your machine calls (Global Standard deployment).')
param agentModel string = 'gpt-4.1-mini'
param agentModelVersion string = '2025-04-14'
param agentCapacity int = 20

@description('Object ID of the account that runs up.ps1. It gets Foundry User on the Foundry resource: it creates the harness agent, calls it, and runs the LangGraph agent, which calls its model with this sign-in.')
param deployerPrincipalId string

@allowed([ 'User', 'ServicePrincipal' ])
param deployerPrincipalType string = 'User'

var suffix = take(uniqueString(resourceGroup().id, namePrefix), 6)
var aiName = '${namePrefix}-ai-${suffix}'

var foundryUserRole = '53ca6127-db72-4b80-b1b0-d745d6d5456d' // built-in role definition: Foundry User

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

resource project 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' = {
  parent: ai
  name: projectName
  location: location
  identity: { type: 'SystemAssigned' }
  properties: {}
}

// The Foundry resource accepts one operation at a time (RequestConflict otherwise): the project, then each deployment.
resource harnessDeployment 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = {
  parent: ai
  name: harnessModel
  sku: { name: 'GlobalStandard', capacity: harnessCapacity }
  properties: {
    model: { format: 'OpenAI', name: harnessModel, version: harnessModelVersion }
  }
  dependsOn: [ project ]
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

// You create the harness agent and call it; the LangGraph agent runs on your machine with your sign-in and calls its model.
resource deployerUsesFoundry 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: ai
  name: guid(ai.id, deployerPrincipalId, foundryUserRole)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', foundryUserRole)
    principalId: deployerPrincipalId
    principalType: deployerPrincipalType
  }
}

output aiName string = ai.name
output foundryEndpoint string = 'https://${aiName}.openai.azure.com'
output projectName string = project.name
output projectEndpoint string = 'https://${aiName}.services.ai.azure.com/api/projects/${projectName}'
output harnessModel string = harnessModel
output agentModel string = agentModel
