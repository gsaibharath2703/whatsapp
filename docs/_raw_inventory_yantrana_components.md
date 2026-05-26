# Raw Inventory: Yantrana Components

_Auto-generated from old project exploration. Reference data for FastAPI port._

## Yantrana/Base (Shared Base Classes)

- **BaseEngine.php** – Extends CoreEngine; `customTableResponse()` helper for paginated datatable responses.
- **BaseRepository.php** – Extends CoreRepository; minimal.
- **BaseModel.php** – Extends CoreModel; uses custom `_id` primary key with UID generation; includes `scopeCustomTableOptions()` for search/sort/pagination.
- **BaseController.php**, **AddonBaseController.php** – HTTP controller base classes.
- **BaseRequest.php**, **BaseRequestTwo.php** – Form request base classes.
- **BaseMailer.php** – Email notification sender.
- **BaseMediaEngine.php** – Media file handling base.

## Yantrana/Support (Helpers)

- **app-helpers.php** – `getUserAuthInfo()`, `isLoggedIn()`, vendor settings, permissions.
- **CommonRequest.php**, **CommonPostRequest.php**, **CommonClearPostRequest.php** – Shared request traits.
- **CommonTrait.php**, **Utils.php**, **translation-helpers.php**, **extended-validations.php**, **extended-blade-directive.php**, **GettextScanner.php**, **languages.php**, **custom-tech-config.php**.
- **Country/Models/Country.php** + **Country/Repositories/CountryRepository.php**.

## Yantrana/Services

- **PushBroadcast/PushBroadcast.php** – Push notification delivery.
- **YesFileStorage/YesFileStorage.php** – File storage abstraction (S3, local, etc.).
- **YesTokenAuth/YesTokenAuth.php** – JWT-style token generation/validation for mobile API auth.
- **System/ServerPerformanceMonitorService.php** – CPU/Memory monitoring.

## Component: Auth

### Models
- **AuthModel** (table: `users`, pk: `_id`) – role() BelongsTo, vendor() BelongsTo, vendorUserDetails() HasOne; methods: `verifyTwoFactorAuth()`, `verifyRecoveryCode()`.
- **AuthRoleModel** (table: `user_roles`)
- **LoginLogModel** (table: `login_logs`)

### Repositories
- **AuthRepository**: `fetch(idOrUid)`, `storeUser(data, storeAsVendorUser)`, `fetchNeverActivatedUser(userUid)`, `updateUser(user, updateData, vendorUserData)`, `processTransaction(callback)`.
- **LoginLogRepository**: store/retrieve login activity.

### Engine (AuthEngine)
- `processLogin(request)` – Login + 2FA + token issuance (mobile)
- `processLogout(request)`
- `processForgotPasswordRequest(data)`
- `processPasswordReset(data)`
- `processConfirmPassword(request)`
- `processRegistration(data)` – Create vendor + user account
- `userWelcomeNotifyMail(user)`
- `processUpdatePassword(request)`
- `activationRequiredForRegistration(data)` – Create account requiring email verification
- `processAccountActivation(userUid)`
- `processCreateSocialCallBack(provider)` – Facebook/Google
- `processLoginForUser(userData)`
- `processVerifyTwoFactorAuthentication(request)`

### Requests
- **LoginRequest**, **RegisterRequest**.

### Notifications/Mails
- **ResetPassword** – Password reset email.

## Component: Vendor

### Models
- **VendorModel** (table: `vendors`, pk: `_id`, uses Billable) — title, slug, status, logo_image, type; casts `trial_ends_at`, `ends_at` datetime.
- **VendorSettingsModel** (table: `vendor_settings`) – key-value config.
- **VendorUserModel** (table: `vendor_users`) – user↔vendor link with permissions.

### Repositories
- **VendorRepository**: `storeVendor()`, `fetchVendorsDataTableSource()`, `fetchBySlug()`, `fetchItVendor()`.
- **VendorSettingsRepository**: get/set vendor config.

### Engine (VendorEngine)
- `prepareVendorDataTableList()`
- `getBasicSettings(vendorUid)`
- `pageInfo(pageSlug)` – T&C, refund policy
- `prepareVendorDelete(id/uid)` – Soft-delete (status=5)
- `prepareVendorUpdateData(id/uid)`
- `processVendorUpdate(data)`
- `prepareVendorPasswordData(userIdOrUid)`
- `processChangePasswordBySuperAdmin(data)`
- `processLoginAsVendorAdmin(vendorUid)`
- `processVendorAdminLogoutAs()`
- `prepareVendorPermanentDelete(id/uid)` – Hard delete + disconnect WhatsApp

### Engine (VendorSettingsEngine)
- `prepareConfigurations(pageType)`
- `updateProcess(pageType, data, vendorId)`
- `updateBasicSettingsProcess(data)`
- `deleteItemProcess(items, vendorId)`

### Requests
- **VendorSettingsRequest**.

## Component: Contact

### Models
- **ContactModel** (table: `contacts`, pk: `_id`) – casts: messaged_at datetime, unread_messages_count int, disable_ai_bot int, wa_id string, __data array. JSON `__data` stores contact_notes, contact_metadata, is_blocked, past_ai_summary. Relationships: groups(), labels(), customFieldValues(), country(), lastMessage(), lastIncomingMessage(), unreadMessages(), assignedUser().
- **ContactGroupModel** (`contact_groups`)
- **GroupContactModel** (`group_contacts`) — junction
- **ContactCustomFieldModel** (`contact_custom_fields`)
- **ContactCustomFieldValueModel** (`contact_custom_field_values`)
- **ContactLabelModel** (`contact_labels`) — junction
- **LabelModel** (`labels`)

### Repositories
- **ContactRepository**: `fetchContactDataTableSource(groupIds, groupUid, returnDTResponse)`, `getVendorContact(uid, vendorId)`, plus CRUD/filtering.
- **ContactGroupRepository**, **GroupContactRepository**, **ContactCustomFieldRepository**, **ContactLabelRepository**, **LabelRepository**.

### Engine (ContactEngine)
- `prepareContactDataTableSource(groupUid)`
- `processContactDelete(id/uid)`
- `processContactRemove(id/uid, groupUid)`
- `processSelectedContactsDelete(request)`
- `processDeleteAllContact(data)`
- `processContactCreate(data)`
- `prepareContactUpdateData(id/uid)`
- `processToggleAiBot(id/uid)`
- `processContactUpdate(id/uid, data)`
- `prepareContactRequiredData(groupUid)` – countries, groups, labels
- `processExportContacts(type)`
- `processImportContacts(request, fresh)`
- `processAbortImportContacts()`
- `processAssignChatUser(request)`
- `processAssignGroupsToSelectedContacts(request)`
- `apiProcessUnassignGroupsFromContacts(request)`
- `apiProcessAssignLabelsToContacts(request)`
- `apiProcessUnassignLabelsFromContacts(request)`
- `processUpdateNotes(request)`
- `getLabelsData(contactUid)`
- `createLabelProcess(request)`
- `assignContactLabelsProcess(request)`

### Engine (ContactGroupEngine), Engine (ContactCustomFieldEngine)
- Group CRUD + custom field definition management.

## Component: Campaign

### Models
- **CampaignModel** (`campaigns`, pk: `_id`) – casts scheduled_at datetime, __data array. JSON `__data`: total_contacts, is_all_contacts, is_for_template_language_only, selected_groups, expiry_at, campaign_type, preset_message_id, send_message_via_marketing_message_api. Relations: messageLog, queueMessages, queuePendingMessages (status=1), queueProcessingMessages (status=3), queueFailedMessages (status=2).
- **CampaignGroupModel** (`campaign_groups`)

### Repositories
- **CampaignRepository**: `fetchCampaignDataTableSource(status)`, `fetchCampaignData(id)`, plus CRUD.
- **CampaignGroupRepository**.

### Engine (CampaignEngine)
- `prepareCampaignDataTableSource(status)`
- `processCampaignDelete(id/uid)`
- `processCampaignArchive(id/uid)`
- `processCampaignUnarchive(id/uid)`
- `processCampaignAbort(id/uid)`
- `prepareCampaignUpdateData(id/uid)`
- `prepareCampaignData(id/uid)`
- `prepareCampaignQueueLogList(id/uid, status)`
- `prepareCampaignExecutedLogList(id/uid, status)`
- `prepareCampaignExpiredLogList(id/uid)`
- `processGenerateCampaignExecutedReport(uid)`
- `processGenerateQueueLogCampaignReport(uid)`
- `processGenerateExpiredLogCampaignReport(uid)`
- `prepareCampaignList()`

## Component: BotReply / BotFlow

### Models
- **BotReplyModel** (`bot_replies`, pk: `_id`) – casts __data array, status int. JSON `__data`: interaction_message, media_message, template_message, bot_actions. botFlow() BelongsTo.
- **BotFlowModel** (`bot_flows`, pk: `_id`) – casts __data array, status int. JSON `__data`: flow_builder_data.

### Repositories
- **BotReplyRepository**, **BotFlowRepository**.

### Engine (BotReplyEngine)
- `preDataForBots()` – groups, labels, templates
- `prepareBotReplyDataTableSource(options)`
- `processBotReplyDelete(id/uid)`
- `processBotReplyDuplicate(id/uid)`
- `processBotReplyCreate(request)`
- `prepareBotReplyUpdateData(id/uid)`
- `processBotReplyUpdate(id/uid, request)`
- `prepareAllActiveBots(contactId/uid)`
- `prepareBotPreview(id/uid, contactId/uid)`
- `processSendTestBotReply(id, contactId/uid)`
- `getBotActionSupportData()` – available actions

### Engine (BotFlowEngine)
- `prepareBotFlowDataTableSource()`
- `processBotFlowDelete(id/uid)`
- `processBotFlowCreate(data)`
- `prepareBotFlowUpdateData(id/uid)`
- `processBotFlowUpdate(id/uid, request)`
- `processBotFlowDataUpdate(request)` – save builder state
- `prepareBotFlowBuilderData(id/uid)`

## Component: WhatsAppService

### Models
- **WhatsAppTemplateModel** (`whatsapp_templates`, pk: `_id`) — JSON `__data`: full template object.
- **WhatsAppMessageLogModel** (`whatsapp_message_logs`, pk: `_id`) — casts __data, timestamp, messaged_at, is_incoming_message. JSON `__data`: contact_data, initial_response, media_values, template_proforma, template_components, template_component_values, webhook_responses, options, interaction_message_data, other_message_data, system_message_data, campaign_type, preset_message_id, send_message_via_marketing_message_api. Appends: formatted_message_time, formatted_message_ago_time, whatsapp_message_error, formatted_updated_time.
- **WhatsAppMessageQueueModel** (`whatsapp_message_queue`, pk: `_id`) — fillable: status; casts __data, scheduled_at, status, retries. JSON `__data`: process_response, contact_data, campaign_data, expiry_at, campaign_type, preset_message_id.
- **WhatsAppWebhookModel** (`whatsapp_webhooks` or `whatsapp_webhook_queue`).

### Repositories
- **WhatsAppTemplateRepository**: `getApprovedTemplatesByNewest()` + CRUD.
- **WhatsAppMessageLogRepository**, **WhatsAppMessageQueueRepository**.

### Service: WhatsAppApiService (implements WhatsAppServiceEngineInterface)
Cloud API v25.0 wrapper. Public methods:
- `getTemplates()`, `getTemplate(id)`, `getTemplateRejectionReason(id)`, `deleteTemplate(name, hsm_id)`
- `sendTemplateMessage(name, language, toNumber, components, vendorId, options)`
- `sendTemplateMessageViaPool(pool, queueUid, name, language, toNumber, components, vendorId, options)`
- `sendMessage(toNumber, body, vendorId, options)`
- `sendInteractiveMessage(toNumber, messageData, vendorId, options)`
- `sendMediaMessage(toNumber, type, mediaLink, caption, filename, vendorId, options)`
- `markAsRead(toNumber, messageId, vendorId, options)`
- `healthStatus()`, `phoneNumbers()`
- `getMarketingMessageOnboardingStatus()`, `processEnableTemplateAnalytics()`
- `businessProfile(phoneNumberId)`, `updateBusinessProfile(phoneNumberId, data)`
- `displayName(phoneNumberId)`, `phoneInfo(phoneNumberId)`, `newDisplayName(phoneNumberId)`, `updateDisplayName(request)`
- `registerPhoneNumber(phoneNumberId, data)`, `requestTwoStepVerificationSet(phoneNumberId, data)`
- `uploadMedia(file, mimeType)`, `uploadResumableMedia(fileName, options)`, `downloadMedia(mediaId, vendorId)`
- `createTemplate(name, language, category, components, vendorId)`, `updateTemplate(templateId, name, components, vendorId)`
- `getTemplateAnalytics(data, vendorId)`
- `blockContact(phoneNumber)`, `unBlockContact(phoneNumber)`

### Service: WhatsAppConnectApiService (embedded signup & setup)
- `processEmbeddedSignUp(request)`
- `getPhoneNumbers(wabaId, accessToken)`
- `generateAppAccessToken(appId, appSecret)` (not in use)
- `connectWebhookOverrides(vendorUid, wabaId)`
- `removeExistingWebhooks(wabaId, accessToken)`
- `connectBaseWebhook(appId, appSecret, vendorUid)`
- `disconnectBaseWebhook(appId, appSecret, wabaId)`
- `debugTokenInfo(appId, appSecret, inputToken)`

### Service: OpenAiService
- AI message generation/analysis.

### Engine (WhatsAppServiceEngine)
- `sendMessageData(contactUid)`, `campaignRequiredData()`, `processTemplateChange(templateId, pageType)`
- `processSendMessageForContact(request)`
- `getCurrentBillingCycleDates(startDate)`
- `prepareTargetContactCountData(data)`
- `processAPICampaignCreate(request)`, `processCampaignCreate(request)`, `processCampaignSchedule()`
- `sendTemplateMessageProcess(request, contact, isCampaign, campaignId, vendorId, template, inputs)`
- `sendInteractiveMessageProcess(request, isMediaMsg, vendorId, options)`
- `markAsReadProcess(contact, vendorId)`
- `chatData(contactUid, assigned)`, `contactChatData(id/uid)`, `contactsData(contactUid, assigned)`
- `processClearChatHistory(contactUid)`
- `processSendChatMessage(request, isMediaMsg, vendorId, options)`
- `validateTestBotReply(testBotId)`
- `processReplyBot(contact, messageBody, testBotId, options)`
- `jsonToListRecursive(data, indentLevel)`
- `processWebhook(request, vendorUid)`, `processWebhookRequest(request, vendorUid)`
- `sanitizeSdp(sdp)`
- `updateUnreadCount()`, `refreshHealthStatus()`, `processSyncPhoneNumbers()`, `processEnableTemplateAnalytics()`
- `setupWhatsAppEmbeddedSignUpProcess(request)`
- `processDisconnectAccount(vendorId)`, `processDisconnectWebhook(vendorId)`, `processConnectWebhook()`
- `processRequeueFailedMessages(request, campaignUid)`
- `requestBusinessProfile(phoneNumberId)`, `requestUpdateBusinessProfile(request)`
- `requestDisplayName(phoneNumberId)`, `requestUpdateDisplayName(request)`
- `processRegisterPhoneNumber(data)`, `processTwoStepVerification(request)`
- `fetchWhatsappMessageLogData(type, startDate, endDate)`

## Component: Subscription

### Models
- **SubscriptionModel** (`subscriptions`, pk: `id`) — Laravel Cashier standard.
- **ManualSubscriptionModel** (`manual_subscriptions`, pk: `_id`).

### Repositories
- **SubscriptionRepository**, **ManualSubscriptionRepository**.

### Engine (SubscriptionEngine)
- `subscriber(vendorUid)`, `getCurrentPlan(planId, withSubscription, vendorId)`, `prepareData()`
- `processCancellation(vendorUid, discardGracePeriod)`, `processResume()`
- `processChangePlan(request)`, `processRedirectToBillingPortal()`, `processDownloadInvoice(invoiceId)`
- `processCreate(request)`, `validateStripeApiKey()`
- `processDeleteSubscriptionEntries()`
- `prepareSubscriptionDataTableList()`

### Engine (ManualSubscriptionEngine) – manual plan mgmt.

### Payment Engines
- **PaypalEngine**, **PaystackEngine**, **PhonePeEngine**, **RazorpayEngine**, **YoomoneyEngine**.

## Component: Dashboard

### Engine (DashboardEngine)
- Dashboard statistics, contact count, unread messages, template stats, campaign perf, message volume trends.
- **DashboardRepository** – aggregated metrics.

## Component: Configuration

### Engine (ConfigurationEngine)
- `prepareConfigurations(pageType)`, `processConfigurationsStore(pageType, data, ignoreOtherFields)`
- `processProductRegistration(data)`, `processProductRegistrationRemoval()`
- `processSubscriptionPlans(data)`
- `processInstallAddon(request)`

### Model
- **ConfigurationModel** (`configurations`).

### Request
- **ConfigurationRequest**.

## Component: User

### Models
- **AuthModel** (used as User).
- **ActivityLogModel** (`activity_logs`, pk: `_id`, no UID) — activity is array column.
- **UserDeviceModel** (`user_devices`).

### Repositories
- **UserRepository**: `fetch(id/uid)`, `with(relations)`, CRUD.
- **ActivityLogRepository**, **UserDeviceRepository**.

### Engine (UserEngine)
- `prepare2FAQrCode()`, `process2FAuthenticationConfirm(data)`
- `processUpdateProfile(data)`
- `prepareUserDataTableSource()` – team members datatable
- `processUserDelete(id/uid)`
- `processLogoutAs()`, `processLoginAs(id/uid)`
- `processUserCreate(data)`, `processUserUpdate(id/uid, request)`, `prepareUserUpdateData(id/uid)`
- `prepareVendorUpdateData(id/uid)`
- `processStoreUserDeviceToken(data)`

### Requests
- **StoreDeviceTokenRequest**.

## Component: Media

### Engine (MediaEngine)
- `processUploadLogo(file, requestFor)`, `processUploadDarkThemeLogo(file, requestFor)`
- `processVendorUpload(file, requestFor, allowedItems)`
- `processUploadSmallLogo(file, requestFor)`
- `processUploadProfilePicture(file)`
- `deleteVendorMediaFiles(vendorUid)`

## Component: Page

- **PageModel** (`pages`), **PageRepository**, **PageEngine** – static pages CRUD.

## Component: Home / Translation / UserDevice

- **HomeEngine** – homepage/welcome data.
- **TranslationEngine**: `processLanguageAdd(data)`, `processLanguageUpdate(data)`, `processTranslationUpdate(data)`.
- Requests: **LanguageAddRequest**, **LanguageUpdateRequest**, **TranslationUpdateRequest**.

## Yantrana/__Laraware (framework core)
- **CoreController**, **CoreEngine**, **CoreModel**, **CoreRepository**, **CoreRequest**, **CoreMailer**, **EngineResponse**.
- **NativeSession**, **Security**, **LarawareServiceProvider**.

## Key Patterns
1. Repository pattern (DB access).
2. Engine pattern (business logic; public methods are entry points).
3. Form request validation.
4. JSON columns (`__data` for complex/extensible data).
5. Custom string primary keys `_id` (UID) with `_uid` exposed externally.
6. Soft-delete via status field (1=active, 5=deleted).
7. Multi-tenant — `vendors__id` on nearly every table.
8. Key-value `vendor_settings` for per-vendor config.
9. WhatsApp Cloud API v25.0 direct integration.
10. Webhook → DB queue → background processor.
11. DB transactions for critical operations.
