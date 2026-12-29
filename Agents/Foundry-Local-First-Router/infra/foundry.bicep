param location string
param userObjectId string
param modelName string
param modelVersion string
param skuName string
param capacity int

var accountName = 'local-first-${uniqueString(resourceGroup().id)}'
// Built-in role "Cognitive Services OpenAI User": call deployed models, change nothing.
var openAIUserRoleDefinition = '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd'

resource account 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: accountName
  location: location
  kind: 'AIServices'
  sku: { name: 'S0' }
  identity: { type: 'SystemAssigned' }
  properties: {
    customSubDomainName: accountName
    disableLocalAuth: true
    publicNetworkAccess: 'Enabled'
  }
}

resource deployment 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = {
  parent: account
  name: modelName
  sku: { name: skuName, capacity: capacity }
  properties: {
    model: { format: 'OpenAI', name: modelName, version: modelVersion }
  }
}

resource access 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(account.id, userObjectId, openAIUserRoleDefinition)
  scope: account
  properties: {
    principalId: userObjectId
    principalType: 'User'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', openAIUserRoleDefinition)
  }
}

output endpoint string = 'https://${account.name}.openai.azure.com'
output deployment string = deployment.name
output account string = account.name
