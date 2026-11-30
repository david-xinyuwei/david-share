// Every Azure resource of the sample. infra/up.ps1 deploys it twice: first with image = '' (identity, registry,
// Foundry resource with project and model deployments, roles, Container Apps environment), then, after the image is
// built in the registry, with image and a2aKey set (the container app with the LangGraph agent, and the RemoteA2A
// connection of the Foundry project that points at it).

@description('Region of every resource. The Microsoft Copilot harness (preview) must be offered there.')
param location string = resourceGroup().location

@description('Prefix of the resource names: 3 to 10 lowercase letters and digits.')
@minLength(3)
@maxLength(10)
param namePrefix string = 'harnessa2a'

@description('Model of the Copilot harness agent (Global Standard deployment).')
param harnessModel string = 'gpt-5.5'
param harnessModelVersion string = '2026-04-24'
@description('Thousands of tokens per minute for the harness model; a harness turn sends tens of thousands of input tokens.')
param harnessCapacity int = 200

@description('Model the LangGraph agent calls (Global Standard deployment).')
param agentModel string = 'gpt-4.1-mini'
param agentModelVersion string = '2025-04-14'
param agentCapacity int = 20

@description('Object ID of the account that runs up.ps1; it gets Azure AI User on the Foundry resource to create and call the agent.')
param deployerPrincipalId string

@allowed([ 'User', 'ServicePrincipal' ])
param deployerPrincipalType string = 'User'

@description('Container image of the LangGraph agent in this registry; empty on the first pass.')
param image string = ''

@description('Bearer key the A2A endpoint requires; the RemoteA2A connection sends it. Empty on the first pass.')
@secure()
param a2aKey string = ''

param projectName string = 'harness-a2a'
param connectionName string = 'fxdesk-a2a'

var suffix = take(uniqueString(resourceGroup().id, namePrefix), 6)
var aiName = '${namePrefix}-ai-${suffix}'
var acrName = '${namePrefix}acr${suffix}'
var appName = '${namePrefix}-fxdesk'
var withApp = !empty(image)

var acrPullRole = '7f951dda-4ed3-4680-a7ca-43fe172d538d' // built-in role definition: AcrPull
var openAiUserRole = '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd' // built-in role definition: Cognitive Services OpenAI User
var azureAiUserRole = '53ca6127-db72-4b80-b1b0-d745d6d5456d' // built-in role definition: Azure AI User

resource identity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${namePrefix}-id'
  location: location
}

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: acrName
  location: location
  sku: { name: 'Basic' }
  properties: { adminUserEnabled: false }
}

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
    disableLocalAuth: true
  }
}

resource project 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' = {
  parent: ai
  name: projectName
  location: location
  identity: { type: 'SystemAssigned' }
  properties: {}
}

// The Foundry resource accepts one operation at a time (RequestConflict otherwise): project, then each deployment.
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

resource acrPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: acr
  name: guid(acr.id, identity.id, acrPullRole)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', acrPullRole)
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource agentModelUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: ai
  name: guid(ai.id, identity.id, openAiUserRole)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', openAiUserRole)
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource deployerAiUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: ai
  name: guid(ai.id, deployerPrincipalId, azureAiUserRole)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', azureAiUserRole)
    principalId: deployerPrincipalId
    principalType: deployerPrincipalType
  }
}

resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: '${namePrefix}-logs-${suffix}'
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
  }
}

resource env 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: '${namePrefix}-env'
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logs.properties.customerId
        sharedKey: logs.listKeys().primarySharedKey
      }
    }
  }
}

resource app 'Microsoft.App/containerApps@2024-03-01' = if (withApp) {
  name: appName
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: { '${identity.id}': {} }
  }
  properties: {
    managedEnvironmentId: env.id
    configuration: {
      ingress: { external: true, targetPort: 8080, transport: 'auto', allowInsecure: false }
      registries: [ { server: acr.properties.loginServer, identity: identity.id } ]
      secrets: [ { name: 'a2a-key', value: a2aKey } ]
    }
    template: {
      containers: [
        {
          name: 'fxdesk'
          image: image
          resources: { cpu: json('0.5'), memory: '1Gi' }
          env: [
            { name: 'A2A_API_KEY', secretRef: 'a2a-key' }
            { name: 'A2A_PUBLIC_URL', value: 'https://${appName}.${env.properties.defaultDomain}' }
            { name: 'AZURE_OPENAI_ENDPOINT', value: 'https://${aiName}.openai.azure.com/' }
            { name: 'AZURE_OPENAI_DEPLOYMENT', value: agentModel }
            { name: 'AZURE_CLIENT_ID', value: identity.properties.clientId }
            { name: 'PORT', value: '8080' }
          ]
        }
      ]
      scale: { minReplicas: 1, maxReplicas: 1 }
    }
  }
  dependsOn: [ acrPull, agentModelUser, agentDeployment ]
}

// RemoteA2A connection with key auth: Foundry sends "Authorization: Bearer <a2aKey>" to the agent.
resource connection 'Microsoft.CognitiveServices/accounts/projects/connections@2025-04-01-preview' = if (withApp) {
  parent: project
  name: connectionName
  properties: {
    category: 'RemoteA2A'
    authType: 'CustomKeys'
    target: 'https://${appName}.${env.properties.defaultDomain}'
    isSharedToAll: true
    credentials: { keys: { Authorization: 'Bearer ${a2aKey}' } }
    metadata: { ApiType: 'Azure' }
  }
  dependsOn: [ app ]
}

output aiName string = ai.name
output projectName string = project.name
output projectEndpoint string = 'https://${aiName}.services.ai.azure.com/api/projects/${projectName}'
output acrName string = acr.name
output acrLoginServer string = acr.properties.loginServer
output appName string = appName
output appUrl string = 'https://${appName}.${env.properties.defaultDomain}'
output connectionName string = connectionName
output harnessModel string = harnessModel
output agentModel string = agentModel
output identityClientId string = identity.properties.clientId
