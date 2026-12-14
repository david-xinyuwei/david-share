// Every Azure resource of the hosted-agent edition, in one resource group.
// Deployed twice by infra/up-hosted.ps1: first without the web front (models, project, registry, identities, roles,
// Container Apps environment), then, after the images are built and the hosted agent exists, with the web front and the
// agent's model role. Removed by infra/down.ps1.
targetScope = 'resourceGroup'

@description('Region of the Foundry resource, its project and models, the hosted agent and the registry. It must offer hosted agents and the models.')
param location string = resourceGroup().location

@description('Region of the web front (Container Apps environment). Empty: the same as location.')
param frontLocation string = ''

@description('Lowercase prefix of the resource names. A hash of the resource group id is appended where a name must be globally unique.')
@minLength(3)
@maxLength(12)
param namePrefix string = 'thermal'

@description('Name of the Foundry project that holds the hosted agent.')
param projectName string = 'studio'

@description('Text model: deployment name and model name.')
param gptModel string = 'gpt-6.2-astra'

@description('Text model version.')
param gptModelVersion string = '2026-11-17'

@allowed([
  'GlobalStandard'
  'DataZoneStandard'
])
param gptSku string = 'GlobalStandard'

@description('Text model capacity in thousands of tokens per minute.')
@minValue(1)
param gptCapacity int = 100

@description('Deploy an image model for the photoreal renders and the concept image.')
param deployImageModel bool = true

param imageModelName string = 'gpt-image-2.5-sunburst'
param imageModelVersion string = '2026-09-08'

@minValue(1)
param imageCapacity int = 2

@description('Object id of the user or service principal that runs up-hosted.ps1: it creates the agent versions (Foundry User). Empty: none.')
param deployerPrincipalId string = ''

@allowed([
  'User'
  'ServicePrincipal'
])
param deployerPrincipalType string = 'User'

@description('Second pass: create the web front.')
param deployFront bool = false

@description('Second pass: object id of the hosted agent\'s own identity (instance identity); it gets model access.')
param agentPrincipalId string = ''

@description('Second pass: image of the web front (the same image as the agent).')
param frontImage string = ''

@description('Second pass: the hosted agent\'s endpoint, https://<resource>.services.ai.azure.com/api/projects/<project>/agents/<agent>.')
param agentEndpoint string = ''

param portalUsername string = 'studio'

@secure()
param portalPassword string = ''

@secure()
param sessionSecret string = ''

var prefix = toLower(namePrefix)
var suffix = uniqueString(resourceGroup().id)
var aiName = '${prefix}-ai-${suffix}'
var acrName = '${replace(prefix, '-', '')}acr${suffix}'
var frontRegion = empty(frontLocation) ? location : frontLocation
// Built-in roles. AcrPull: pull images. Foundry User: create agent versions. Foundry Agent Consumer: call an agent.
// Cognitive Services OpenAI User: model inference with a Microsoft Entra token, nothing else.
var acrPullRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d')
var foundryUserRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '53ca6127-db72-4b80-b1b0-d745d6d5456d')
var agentConsumerRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'eed3b665-ab3a-47b6-8f48-c9382fb1dad6')
var openAiUserRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd')

resource ai 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: aiName
  location: location
  kind: 'AIServices'
  sku: {
    name: 'S0'
  }
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    customSubDomainName: aiName
    allowProjectManagement: true
    publicNetworkAccess: 'Enabled'
    disableLocalAuth: true // Microsoft Entra tokens only
  }
}

resource project 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' = {
  parent: ai
  name: projectName
  location: location
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    displayName: 'Thermal 3D Modeling Studio'
    description: 'Hosted-agent edition of the Thermal 3D Modeling Studio'
  }
}

// Writes to one Foundry resource run one after another: the project, then each deployment (in parallel they fail with
// RequestConflict "Another operation is in progress").
resource gpt 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = {
  parent: ai
  name: gptModel
  sku: {
    name: gptSku
    capacity: gptCapacity
  }
  properties: {
    model: {
      format: 'OpenAI'
      name: gptModel
      version: gptModelVersion
    }
  }
  dependsOn: [
    project
  ]
}

resource image 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = if (deployImageModel) {
  parent: ai
  name: imageModelName
  sku: {
    name: 'GlobalStandard'
    capacity: imageCapacity
  }
  properties: {
    model: {
      format: 'OpenAI'
      name: imageModelName
      version: imageModelVersion
    }
  }
  dependsOn: [
    gpt
  ]
}

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: acrName
  location: location
  sku: {
    name: 'Basic'
  }
  properties: {
    adminUserEnabled: false
  }
}

resource frontId 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${prefix}-front-id'
  location: location
}

// The region is part of the name: when Container Apps has no capacity for a new environment in one region, up-hosted.ps1
// deploys again with another frontLocation, and the environment of the new region is a new resource.
resource env 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: '${prefix}-env-${frontRegion}'
  location: frontRegion
  properties: {}
}

// The platform pulls the agent's image with the project's identity.
resource projectAcrPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(acr.id, project.id, 'AcrPull')
  scope: acr
  properties: {
    roleDefinitionId: acrPullRole
    principalId: project.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

resource accountAcrPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(acr.id, ai.id, 'AcrPull')
  scope: acr
  properties: {
    roleDefinitionId: acrPullRole
    principalId: ai.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

resource frontAcrPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(acr.id, frontId.id, 'AcrPull')
  scope: acr
  properties: {
    roleDefinitionId: acrPullRole
    principalId: frontId.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource frontCallsAgent 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(project.id, frontId.id, 'FoundryAgentConsumer')
  scope: project
  properties: {
    roleDefinitionId: agentConsumerRole
    principalId: frontId.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource deployerFoundryUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(deployerPrincipalId)) {
  name: guid(ai.id, deployerPrincipalId, 'FoundryUser')
  scope: ai
  properties: {
    roleDefinitionId: foundryUserRole
    principalId: deployerPrincipalId
    principalType: deployerPrincipalType
  }
}

resource agentModels 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (deployFront && !empty(agentPrincipalId)) {
  name: guid(ai.id, agentPrincipalId, 'OpenAIUser')
  scope: ai
  properties: {
    roleDefinitionId: openAiUserRole
    principalId: agentPrincipalId
    principalType: 'ServicePrincipal'
  }
}

var aiEndpoint = 'https://${aiName}.openai.azure.com'
var frontEnv = concat([
  { name: 'STUDIO_ROLE', value: 'front' }
  { name: 'STUDIO_AGENT_ENDPOINT', value: agentEndpoint }
  { name: 'AZURE_CLIENT_ID', value: frontId.properties.clientId }
  { name: 'PORTAL_USERNAME', value: portalUsername }
  { name: 'PORTAL_PASSWORD', secretRef: 'portal-password' }
  { name: 'PORTAL_SESSION_SECRET', secretRef: 'session-secret' }
  { name: 'AOAI_ENDPOINT', value: aiEndpoint }
  { name: 'AOAI_DEPLOYMENT', value: gptModel }
  { name: 'AOAI_REASONING_EFFORT', value: 'low' }
  { name: 'PYTHONNOUSERSITE', value: '1' }
], deployImageModel ? [
  { name: 'AOAI_IMAGE_DEPLOYMENT', value: imageModelName }
] : [])

resource front 'Microsoft.App/containerApps@2024-03-01' = if (deployFront) {
  name: '${prefix}-studio-web'
  location: frontRegion
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${frontId.id}': {}
    }
  }
  properties: {
    managedEnvironmentId: env.id
    configuration: {
      ingress: {
        external: true
        targetPort: 8080
        transport: 'auto'
        allowInsecure: false
      }
      registries: [
        {
          server: acr.properties.loginServer
          identity: frontId.id
        }
      ]
      secrets: [
        {
          name: 'portal-password'
          value: portalPassword
        }
        {
          name: 'session-secret'
          value: sessionSecret
        }
      ]
    }
    template: {
      containers: [
        {
          name: 'studio-web'
          image: frontImage
          resources: {
            cpu: json('1.0')
            memory: '2Gi'
          }
          env: frontEnv
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 1
      }
    }
  }
  dependsOn: [
    frontAcrPull
    frontCallsAgent
  ]
}

output aiName string = ai.name
output aiEndpoint string = aiEndpoint
output location string = location
output frontLocation string = frontRegion
output projectEndpoint string = 'https://${aiName}.services.ai.azure.com/api/projects/${projectName}'
output acrName string = acr.name
output acrLoginServer string = acr.properties.loginServer
output frontIdentityClientId string = frontId.properties.clientId
output gpt6Deployment string = gpt.name
output imageDeployment string = deployImageModel ? imageModelName : ''
output frontApp string = deployFront ? front!.name : ''
output fqdn string = deployFront ? front!.properties.configuration.ingress.fqdn : ''
