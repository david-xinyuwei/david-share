targetScope = 'subscription'

@description('Resource group to create or update. infra/down.ps1 deletes it as a whole.')
param resourceGroupName string

@description('Region of the Microsoft Foundry resource.')
param location string

@description('Object ID of the person who runs the application. That account calls the model with its own Entra ID sign-in.')
param userObjectId string

@description('Model that answers the questions sent to the cloud.')
param modelName string = 'gpt-6-sol'
param modelVersion string = '2026-09-22'

@allowed(['GlobalStandard', 'DataZoneStandard', 'Standard'])
param skuName string = 'GlobalStandard'

@description('Rate limit in thousands of tokens per minute. Standard deployments bill per token, not for this number.')
param capacity int = 50

resource group 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: resourceGroupName
  location: location
  tags: { purpose: 'foundry-local-first-router' }
}

module foundry 'foundry.bicep' = {
  name: 'foundry-local-first-router'
  scope: group
  params: {
    location: location
    userObjectId: userObjectId
    modelName: modelName
    modelVersion: modelVersion
    skuName: skuName
    capacity: capacity
  }
}

output endpoint string = foundry.outputs.endpoint
output deployment string = foundry.outputs.deployment
output account string = foundry.outputs.account
