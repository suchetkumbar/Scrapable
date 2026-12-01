/**
 * Generated from the backend's OpenAPI schema by scripts/generate-api-types.mjs.
 * Do not edit by hand: run `npm run api:types` after changing backend schemas.
 */

export interface paths {
    "/api/account": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Delete Account */
        delete: operations["delete_account_api_account_delete"];
        options?: never;
        head?: never;
        /** Update Profile */
        patch: operations["update_profile_api_account_patch"];
        trace?: never;
    };
    "/api/account/api-keys": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Api Keys */
        get: operations["list_api_keys_api_account_api_keys_get"];
        put?: never;
        /** Create Api Key */
        post: operations["create_api_key_api_account_api_keys_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/account/api-keys/{key_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /** Revoke Api Key */
        delete: operations["revoke_api_key_api_account_api_keys__key_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/account/password": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Change Password */
        post: operations["change_password_api_account_password_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/account/usage": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Usage */
        get: operations["usage_api_account_usage_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/login": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Login */
        post: operations["login_api_auth_login_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/logout": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Logout */
        post: operations["logout_api_auth_logout_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Me */
        get: operations["me_api_auth_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/providers": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Providers */
        get: operations["providers_api_auth_providers_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/register": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Register */
        post: operations["register_api_auth_register_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/monitors": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Monitors */
        get: operations["list_monitors_api_monitors_get"];
        put?: never;
        /** Create Monitor */
        post: operations["create_monitor_api_monitors_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/monitors/{monitor_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Monitor */
        get: operations["get_monitor_api_monitors__monitor_id__get"];
        /** Update Monitor */
        put: operations["update_monitor_api_monitors__monitor_id__put"];
        post?: never;
        /** Delete Monitor */
        delete: operations["delete_monitor_api_monitors__monitor_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/monitors/{monitor_id}/run": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Run Monitor Now */
        post: operations["run_monitor_now_api_monitors__monitor_id__run_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/monitors/{monitor_id}/runs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Runs */
        get: operations["list_runs_api_monitors__monitor_id__runs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/monitors/{monitor_id}/test-notification": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Test Notification */
        post: operations["test_notification_api_monitors__monitor_id__test_notification_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/recipes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Recipes */
        get: operations["list_recipes_api_recipes_get"];
        put?: never;
        /** Create Recipe */
        post: operations["create_recipe_api_recipes_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/recipes/templates": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Templates */
        get: operations["list_templates_api_recipes_templates_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/recipes/{recipe_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Recipe */
        get: operations["get_recipe_api_recipes__recipe_id__get"];
        /** Update Recipe */
        put: operations["update_recipe_api_recipes__recipe_id__put"];
        post?: never;
        /** Delete Recipe */
        delete: operations["delete_recipe_api_recipes__recipe_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/results": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Results */
        get: operations["list_results_api_results_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/results/{result_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Result */
        get: operations["get_result_api_results__result_id__get"];
        put?: never;
        post?: never;
        /** Delete Result */
        delete: operations["delete_result_api_results__result_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scrape/jobs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Active Jobs
         * @description Your queued and running jobs, newest first.
         */
        get: operations["list_active_jobs_api_scrape_jobs_get"];
        put?: never;
        /** Create Scrape Job */
        post: operations["create_scrape_job_api_scrape_jobs_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scrape/jobs/{job_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Scrape Job */
        get: operations["get_scrape_job_api_scrape_jobs__job_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scrape/jobs/{job_id}/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Cancel Scrape Job */
        post: operations["cancel_scrape_job_api_scrape_jobs__job_id__cancel_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scrape/jobs/{job_id}/events": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Stream Scrape Job */
        get: operations["stream_scrape_job_api_scrape_jobs__job_id__events_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/system/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Health */
        get: operations["get_health_api_system_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** ActiveJobsResponse */
        ActiveJobsResponse: {
            /** Items */
            items: components["schemas"]["ScrapeJobStatusResponse"][];
        };
        /** ApiKeyCreateRequest */
        ApiKeyCreateRequest: {
            /** Name */
            name: string;
        };
        /** ApiKeyCreatedResponse */
        ApiKeyCreatedResponse: {
            /**
             * Createdat
             * Format: date-time
             */
            createdAt: string;
            /** Id */
            id: string;
            /**
             * Key
             * @description The full key. It is shown only once.
             */
            key: string;
            /** Lastusedat */
            lastUsedAt: string | null;
            /** Name */
            name: string;
            /**
             * Prefix
             * @description The first characters of the key, to tell keys apart.
             */
            prefix: string;
        };
        /** ApiKeyListResponse */
        ApiKeyListResponse: {
            /** Items */
            items: components["schemas"]["ApiKeyResponse"][];
        };
        /** ApiKeyResponse */
        ApiKeyResponse: {
            /**
             * Createdat
             * Format: date-time
             */
            createdAt: string;
            /** Id */
            id: string;
            /** Lastusedat */
            lastUsedAt: string | null;
            /** Name */
            name: string;
            /**
             * Prefix
             * @description The first characters of the key, to tell keys apart.
             */
            prefix: string;
        };
        /** AuthProviders */
        AuthProviders: {
            /** Github */
            github: boolean;
            /**
             * Password
             * @default true
             */
            password: boolean;
            /** Registration */
            registration: boolean;
        };
        /** BrowserStatus */
        BrowserStatus: {
            /** Browser */
            browser: string;
            /** Installed */
            installed: boolean;
        };
        /** CapacityStatus */
        CapacityStatus: {
            /** Maxconcurrentjobs */
            maxConcurrentJobs: number;
            /** Queuedjobs */
            queuedJobs: number;
            /** Runningjobs */
            runningJobs: number;
        };
        /** CategoryCount */
        CategoryCount: {
            /** Count */
            count: number;
            /** Key */
            key: string;
            /** Label */
            label: string;
        };
        /** ChangePasswordRequest */
        ChangePasswordRequest: {
            /** Currentpassword */
            currentPassword?: string | null;
            /** Newpassword */
            newPassword: string;
        };
        /** ChangedRowResponse */
        ChangedRowResponse: {
            /** Fields */
            fields: components["schemas"]["FieldChangeResponse"][];
            /** Key */
            key: string;
            /** Row */
            row: {
                [key: string]: string | string[] | null;
            };
        };
        /** ClassificationAlternative */
        ClassificationAlternative: {
            /** Confidence */
            confidence: number;
            /** Key */
            key: string;
            /** Label */
            label: string;
        };
        /** ClassificationReport */
        ClassificationReport: {
            /** Alternatives */
            alternatives: components["schemas"]["ClassificationAlternative"][];
            /** Confidence */
            confidence: number;
            /** Heuristicscore */
            heuristicScore: number;
            /** Key */
            key: string;
            /** Label */
            label: string;
            /** Rationale */
            rationale: string[];
            /** Semanticscore */
            semanticScore: number;
        };
        /** Dataset */
        Dataset: {
            /** Columns */
            columns: components["schemas"]["DatasetColumn"][];
            /** Errors */
            errors?: string[];
            /** Itemselector */
            itemSelector?: string | null;
            /**
             * Key
             * @description Stable identifier, unique within one result.
             */
            key: string;
            /** Label */
            label: string;
            /** Rows */
            rows: {
                [key: string]: string | string[] | null;
            }[];
            /**
             * Source
             * @enum {string}
             */
            source: "recipe" | "detected" | "structured_data";
            /**
             * Totalrows
             * @description Matching items before the row cap was applied.
             */
            totalRows: number;
        };
        /** DatasetColumn */
        DatasetColumn: {
            /**
             * Attribute
             * @default text
             */
            attribute: string;
            /** Key */
            key: string;
            /** Label */
            label: string;
            /**
             * Multiple
             * @default false
             */
            multiple: boolean;
            /** Selector */
            selector?: string | null;
        };
        /** DeleteAccountRequest */
        DeleteAccountRequest: {
            /**
             * Confirmemail
             * @description Type the account's email to confirm.
             */
            confirmEmail: string;
            /** Password */
            password?: string | null;
        };
        /** Features */
        Features: {
            /** Emailnotifications */
            emailNotifications: boolean;
        };
        /** FieldChangeResponse */
        FieldChangeResponse: {
            /** After */
            after: string | string[] | null;
            /** Before */
            before: string | string[] | null;
            /** Field */
            field: string;
            /** Label */
            label: string;
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /** HealthResponse */
        HealthResponse: {
            browser: components["schemas"]["BrowserStatus"];
            capacity: components["schemas"]["CapacityStatus"];
            features: components["schemas"]["Features"];
            /** Service */
            service: string;
            /** Status */
            status: string;
            /**
             * Timestamp
             * Format: date-time
             */
            timestamp: string;
            /** Version */
            version: string;
        };
        /** LoginRequest */
        LoginRequest: {
            /** Email */
            email: string;
            /** Password */
            password: string;
        };
        /** MeResponse */
        MeResponse: {
            /**
             * Auth
             * @enum {string}
             */
            auth: "session" | "api_key";
            user: components["schemas"]["UserResponse"];
        };
        /** MonitorInput */
        MonitorInput: {
            /** Email */
            email?: string | null;
            /**
             * Enableinfinitescroll
             * @default true
             */
            enableInfiniteScroll: boolean;
            /**
             * Enabled
             * @default true
             */
            enabled: boolean;
            /**
             * Intervalminutes
             * @description How often to check, from minutes up to a week.
             */
            intervalMinutes: number;
            /**
             * Keyfield
             * @description Column that identifies a row across checks. Chosen automatically when empty.
             */
            keyField?: string | null;
            /** Name */
            name: string;
            /**
             * Notifyon
             * @default changes
             * @enum {string}
             */
            notifyOn: "changes" | "every_run";
            /**
             * Pagelimit
             * @default 3
             */
            pageLimit: number;
            /**
             * Paginationmode
             * @default current
             * @enum {string}
             */
            paginationMode: "current" | "next" | "all";
            /**
             * Recipeid
             * @description Extract with this recipe.
             */
            recipeId?: string | null;
            /**
             * Url
             * Format: uri
             */
            url: string;
            /**
             * Webhookurl
             * @description Receives a POST for each alert. Slack and Discord webhooks are formatted.
             */
            webhookUrl?: string | null;
        };
        /** MonitorListResponse */
        MonitorListResponse: {
            /** Items */
            items: components["schemas"]["MonitorResponse"][];
        };
        /** MonitorResponse */
        MonitorResponse: {
            /** Consecutivefailures */
            consecutiveFailures: number;
            /**
             * Createdat
             * Format: date-time
             */
            createdAt: string;
            /** Datasetkey */
            datasetKey: string | null;
            /** Email */
            email?: string | null;
            /**
             * Enableinfinitescroll
             * @default true
             */
            enableInfiniteScroll: boolean;
            /**
             * Enabled
             * @default true
             */
            enabled: boolean;
            /** Id */
            id: string;
            /**
             * Intervalminutes
             * @description How often to check, from minutes up to a week.
             */
            intervalMinutes: number;
            /**
             * Keyfield
             * @description Column that identifies a row across checks. Chosen automatically when empty.
             */
            keyField?: string | null;
            /** Lastchangeat */
            lastChangeAt: string | null;
            /** Lastrunat */
            lastRunAt: string | null;
            /** Laststatus */
            lastStatus: ("running" | "first" | "changed" | "unchanged" | "failed") | null;
            /** Name */
            name: string;
            /** Nextrunat */
            nextRunAt: string | null;
            /**
             * Notifyon
             * @default changes
             * @enum {string}
             */
            notifyOn: "changes" | "every_run";
            /**
             * Pagelimit
             * @default 3
             */
            pageLimit: number;
            /**
             * Paginationmode
             * @default current
             * @enum {string}
             */
            paginationMode: "current" | "next" | "all";
            /**
             * Recipeid
             * @description Extract with this recipe.
             */
            recipeId?: string | null;
            /** Recipename */
            recipeName: string | null;
            /**
             * Updatedat
             * Format: date-time
             */
            updatedAt: string;
            /**
             * Url
             * Format: uri
             */
            url: string;
            /**
             * Webhookurl
             * @description Receives a POST for each alert. Slack and Discord webhooks are formatted.
             */
            webhookUrl?: string | null;
        };
        /** MonitorRunListResponse */
        MonitorRunListResponse: {
            /** Items */
            items: components["schemas"]["MonitorRunResponse"][];
            /** Nextcursor */
            nextCursor: string | null;
        };
        /** MonitorRunResponse */
        MonitorRunResponse: {
            /** @description Present when the check found changes. */
            diff: components["schemas"]["RunDiffResponse"] | null;
            /** Error */
            error: string | null;
            /** Finishedat */
            finishedAt: string | null;
            /** Id */
            id: string;
            /** Jobid */
            jobId: string | null;
            /** Monitorid */
            monitorId: string;
            /**
             * Note
             * @description Why a check started a new baseline, if it did.
             */
            note?: string | null;
            /** Notificationerror */
            notificationError: string | null;
            /** Notificationstatus */
            notificationStatus: ("sent" | "failed" | "skipped") | null;
            /** Resultid */
            resultId: string | null;
            /**
             * Startedat
             * Format: date-time
             */
            startedAt: string;
            /**
             * Status
             * @enum {string}
             */
            status: "running" | "first" | "changed" | "unchanged" | "failed";
            summary: components["schemas"]["RunSummary"] | null;
        };
        /** NotificationTestResponse */
        NotificationTestResponse: {
            /**
             * Channels
             * @description Outcome per channel: 'sent' or an error message.
             */
            channels: {
                [key: string]: string;
            };
        };
        /** PaginationCandidate */
        PaginationCandidate: {
            /**
             * Current
             * @default false
             */
            current: boolean;
            /**
             * Disabled
             * @default false
             */
            disabled: boolean;
            /** Href */
            href?: string | null;
            /**
             * Kind
             * @enum {string}
             */
            kind: "next" | "numbered" | "load_more";
            /** Label */
            label: string;
            /** Pagenumber */
            pageNumber?: number | null;
            /** Selector */
            selector?: string | null;
        };
        /** PaginationPageSummary */
        PaginationPageSummary: {
            /** Finalurl */
            finalUrl: string;
            /** Headings */
            headings: number;
            /** Images */
            images: number;
            /** Links */
            links: number;
            /** Pagenumber */
            pageNumber: number;
            /** Paragraphs */
            paragraphs: number;
            /** Statuscode */
            statusCode: number | null;
            /** Tables */
            tables: number;
            /** Title */
            title: string;
            /** Url */
            url: string;
        };
        /** PaginationReport */
        PaginationReport: {
            /** Candidates */
            candidates: components["schemas"]["PaginationCandidate"][];
            /** Haspagination */
            hasPagination: boolean;
            /**
             * Mode
             * @enum {string}
             */
            mode: "current" | "next" | "all";
            /** Nexturl */
            nextUrl?: string | null;
            /** Pagelimit */
            pageLimit: number;
            /** Pagesummaries */
            pageSummaries: components["schemas"]["PaginationPageSummary"][];
            /** Pagesrequested */
            pagesRequested: number;
            /** Pagesscraped */
            pagesScraped: number;
            /** Stoppedreason */
            stoppedReason?: string | null;
            /** Strategy */
            strategy: string;
            /** Supportsinfinitescroll */
            supportsInfiniteScroll: boolean;
            /** Visitedurls */
            visitedUrls: string[];
        };
        /** RecipeField */
        RecipeField: {
            /**
             * Attribute
             * @default text
             */
            attribute: string;
            /**
             * Multiple
             * @description Keep every match instead of only the first.
             * @default false
             */
            multiple: boolean;
            /** Name */
            name: string;
            /**
             * Selector
             * @description CSS selector relative to each item. Leave empty to read the item itself.
             * @default
             */
            selector: string;
        };
        /** RecipeInput */
        RecipeInput: {
            /**
             * Description
             * @default
             */
            description: string;
            /** Fields */
            fields: components["schemas"]["RecipeField"][];
            /** Itemselector */
            itemSelector: string;
            /** Name */
            name: string;
            /**
             * Site
             * @description Hostname the recipe is for, such as books.toscrape.com. Used for suggestions.
             */
            site?: string | null;
        };
        /** RecipeListResponse */
        RecipeListResponse: {
            /** Items */
            items: components["schemas"]["RecipeResponse"][];
        };
        /** RecipeResponse */
        RecipeResponse: {
            /**
             * Createdat
             * Format: date-time
             */
            createdAt: string;
            /**
             * Description
             * @default
             */
            description: string;
            /** Fields */
            fields: components["schemas"]["RecipeField"][];
            /** Id */
            id: string;
            /** Itemselector */
            itemSelector: string;
            /** Name */
            name: string;
            /**
             * Site
             * @description Hostname the recipe is for, such as books.toscrape.com. Used for suggestions.
             */
            site?: string | null;
            /**
             * Updatedat
             * Format: date-time
             */
            updatedAt: string;
        };
        /**
         * RecipeSpec
         * @description What to extract: one row per element matching ``item_selector``, one column per field.
         */
        RecipeSpec: {
            /** Fields */
            fields: components["schemas"]["RecipeField"][];
            /** Itemselector */
            itemSelector: string;
            /** Name */
            name?: string | null;
        };
        /** RecipeTemplate */
        RecipeTemplate: {
            /** Description */
            description: string;
            /** Fields */
            fields: components["schemas"]["RecipeField"][];
            /** Itemselector */
            itemSelector: string;
            /** Key */
            key: string;
            /** Name */
            name: string;
        };
        /** RecipeTemplateListResponse */
        RecipeTemplateListResponse: {
            /** Items */
            items: components["schemas"]["RecipeTemplate"][];
        };
        /** RegisterRequest */
        RegisterRequest: {
            /** Email */
            email: string;
            /**
             * Name
             * @default
             */
            name: string;
            /** Password */
            password: string;
        };
        /** ResultListResponse */
        ResultListResponse: {
            /**
             * Categories
             * @description Counts per category for the current search, ignoring the category filter.
             */
            categories: components["schemas"]["CategoryCount"][];
            /** Items */
            items: components["schemas"]["ResultSummary"][];
            /** Nextcursor */
            nextCursor: string | null;
            /**
             * Total
             * @description Results matching the search and category filters.
             */
            total: number;
        };
        /** ResultSummary */
        ResultSummary: {
            /** Categorykey */
            categoryKey: string;
            /** Categorylabel */
            categoryLabel: string;
            /**
             * Createdat
             * Format: date-time
             */
            createdAt: string;
            /** Description */
            description: string;
            /** Finalurl */
            finalUrl: string;
            /** Id */
            id: string;
            /** Jobid */
            jobId: string;
            /** Pagesscraped */
            pagesScraped: number;
            /** Statuscode */
            statusCode: number | null;
            /** Title */
            title: string;
            /** Url */
            url: string;
        };
        /** RobotsReport */
        RobotsReport: {
            /** Allowed */
            allowed: boolean;
            /** Status */
            status: string;
            /** Url */
            url: string;
        };
        /** RunDiffResponse */
        RunDiffResponse: {
            /** Added */
            added: {
                [key: string]: string | string[] | null;
            }[];
            /** Changed */
            changed: components["schemas"]["ChangedRowResponse"][];
            /** Columns */
            columns: components["schemas"]["DatasetColumn"][];
            /** Datasetlabel */
            datasetLabel: string;
            /** Keyfield */
            keyField: string | null;
            /** Removed */
            removed: {
                [key: string]: string | string[] | null;
            }[];
        };
        /** RunSummary */
        RunSummary: {
            /**
             * Added
             * @default 0
             */
            added: number;
            /**
             * Changed
             * @default 0
             */
            changed: number;
            /**
             * Removed
             * @default 0
             */
            removed: number;
            /**
             * Total
             * @default 0
             */
            total: number;
        };
        /** ScrapeJobStatusResponse */
        ScrapeJobStatusResponse: {
            /**
             * Createdat
             * Format: date-time
             */
            createdAt: string;
            /** Error */
            error?: string | null;
            /** Finishedat */
            finishedAt?: string | null;
            /** Jobid */
            jobId: string;
            /**
             * Mode
             * @enum {string}
             */
            mode: "current" | "next" | "all";
            /** Pagescompleted */
            pagesCompleted: number;
            /** Pagestarget */
            pagesTarget: number;
            /** Progress */
            progress: number;
            /** @description Included by GET /scrape/jobs/{id} once the job has completed; omitted from events. */
            result?: components["schemas"]["ScrapeResponse"] | null;
            /** Resultid */
            resultId?: string | null;
            /** Stage */
            stage: string;
            /** Startedat */
            startedAt?: string | null;
            /**
             * State
             * @enum {string}
             */
            state: "queued" | "running" | "completed" | "failed" | "cancelled";
            /**
             * Updatedat
             * Format: date-time
             */
            updatedAt: string;
            /** Url */
            url: string;
        };
        /** ScrapeRequest */
        ScrapeRequest: {
            /**
             * Detectlists
             * @description Find repeated items (cards, rows, listings) automatically.
             * @default true
             */
            detectLists: boolean;
            /**
             * Enableinfinitescroll
             * @default true
             */
            enableInfiniteScroll: boolean;
            /**
             * Maxitems
             * @default 80
             */
            maxItems: number;
            /**
             * Pagelimit
             * @default 3
             */
            pageLimit: number;
            /**
             * Paginationmode
             * @default current
             * @enum {string}
             */
            paginationMode: "current" | "next" | "all";
            /**
             * Preview
             * @description A test run, such as from the recipe editor: hidden from history, deleted after a day.
             * @default false
             */
            preview: boolean;
            /** @description Apply an unsaved recipe (for testing). Filled in by the server from recipeId. */
            recipe?: components["schemas"]["RecipeSpec"] | null;
            /**
             * Recipeid
             * @description Apply a saved recipe.
             */
            recipeId?: string | null;
            /**
             * Renderdelayms
             * @default 1200
             */
            renderDelayMs: number;
            /**
             * Timeoutms
             * @default 30000
             */
            timeoutMs: number;
            /**
             * Url
             * Format: uri
             */
            url: string;
        };
        /** ScrapeResponse */
        ScrapeResponse: {
            classification: components["schemas"]["ClassificationReport"];
            /** Datasets */
            datasets?: components["schemas"]["Dataset"][];
            /** Description */
            description: string;
            /** Finalurl */
            finalUrl: string;
            /** Headings */
            headings: string[];
            /** Images */
            images: components["schemas"]["ScrapedImage"][];
            /** Links */
            links: components["schemas"]["ScrapedLink"][];
            /** Meta */
            meta: components["schemas"]["ScrapedMeta"][];
            pagination: components["schemas"]["PaginationReport"];
            /** Paragraphs */
            paragraphs: string[];
            robots: components["schemas"]["RobotsReport"];
            /**
             * Scrapedat
             * Format: date-time
             */
            scrapedAt: string;
            /** Statuscode */
            statusCode: number | null;
            /** Tables */
            tables: components["schemas"]["ScrapedTable"][];
            /** Title */
            title: string;
            /** Url */
            url: string;
        };
        /** ScrapedImage */
        ScrapedImage: {
            /** Alt */
            alt: string;
            /** Src */
            src: string;
        };
        /** ScrapedLink */
        ScrapedLink: {
            /** Href */
            href: string;
            /** Text */
            text: string;
        };
        /** ScrapedMeta */
        ScrapedMeta: {
            /** Key */
            key: string;
            /** Value */
            value: string;
        };
        /** ScrapedTable */
        ScrapedTable: {
            /** Caption */
            caption?: string | null;
            /** Rows */
            rows: string[][];
        };
        /** StoredResultResponse */
        StoredResultResponse: {
            /**
             * Createdat
             * Format: date-time
             */
            createdAt: string;
            /** Id */
            id: string;
            /** Jobid */
            jobId: string;
            /**
             * Monitorid
             * @description The monitor that produced this result, if any.
             */
            monitorId?: string | null;
            /**
             * Recipeid
             * @description The saved recipe this scrape used, if any.
             */
            recipeId?: string | null;
            result: components["schemas"]["ScrapeResponse"];
        };
        /** UpdateProfileRequest */
        UpdateProfileRequest: {
            /** Name */
            name: string;
        };
        /** UsageResponse */
        UsageResponse: {
            /** Dailyscrapequota */
            dailyScrapeQuota: number;
            /** Maxmonitors */
            maxMonitors: number;
            /** Maxrecipes */
            maxRecipes: number;
            /** Monitors */
            monitors: number;
            /** Recipes */
            recipes: number;
            /** Scrapestoday */
            scrapesToday: number;
        };
        /** UserResponse */
        UserResponse: {
            /**
             * Createdat
             * Format: date-time
             */
            createdAt: string;
            /** Email */
            email: string;
            /** Githublinked */
            githubLinked: boolean;
            /** Haspassword */
            hasPassword: boolean;
            /** Id */
            id: string;
            /** Name */
            name: string;
        };
        /** ValidationError */
        ValidationError: {
            /** Context */
            ctx?: Record<string, never>;
            /** Input */
            input?: unknown;
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    delete_account_api_account_delete: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DeleteAccountRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_profile_api_account_patch: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateProfileRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_api_keys_api_account_api_keys_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiKeyListResponse"];
                };
            };
        };
    };
    create_api_key_api_account_api_keys_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ApiKeyCreateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApiKeyCreatedResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    revoke_api_key_api_account_api_keys__key_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                key_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_password_api_account_password_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChangePasswordRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    usage_api_account_usage_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UsageResponse"];
                };
            };
        };
    };
    login_api_auth_login_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["LoginRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    logout_api_auth_logout_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    me_api_auth_me_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeResponse"];
                };
            };
        };
    };
    providers_api_auth_providers_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthProviders"];
                };
            };
        };
    };
    register_api_auth_register_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RegisterRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MeResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_monitors_api_monitors_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MonitorListResponse"];
                };
            };
        };
    };
    create_monitor_api_monitors_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MonitorInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MonitorResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_monitor_api_monitors__monitor_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                monitor_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MonitorResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_monitor_api_monitors__monitor_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                monitor_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MonitorInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MonitorResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_monitor_api_monitors__monitor_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                monitor_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    run_monitor_now_api_monitors__monitor_id__run_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                monitor_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MonitorRunResponse"];
                };
            };
            /** @description A check is already running */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_runs_api_monitors__monitor_id__runs_get: {
        parameters: {
            query?: {
                limit?: number;
                cursor?: string | null;
            };
            header?: never;
            path: {
                monitor_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MonitorRunListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    test_notification_api_monitors__monitor_id__test_notification_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                monitor_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NotificationTestResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_recipes_api_recipes_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RecipeListResponse"];
                };
            };
        };
    };
    create_recipe_api_recipes_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RecipeInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RecipeResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_templates_api_recipes_templates_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RecipeTemplateListResponse"];
                };
            };
        };
    };
    get_recipe_api_recipes__recipe_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                recipe_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RecipeResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_recipe_api_recipes__recipe_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                recipe_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RecipeInput"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RecipeResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_recipe_api_recipes__recipe_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                recipe_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_results_api_results_get: {
        parameters: {
            query?: {
                /** @description Search titles and URLs */
                q?: string | null;
                category?: string | null;
                limit?: number;
                cursor?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ResultListResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_result_api_results__result_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                result_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StoredResultResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_result_api_results__result_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                result_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_active_jobs_api_scrape_jobs_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ActiveJobsResponse"];
                };
            };
        };
    };
    create_scrape_job_api_scrape_jobs_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ScrapeRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScrapeJobStatusResponse"];
                };
            };
            /** @description Unsafe or invalid URL */
            400: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Rate limited */
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    get_scrape_job_api_scrape_jobs__job_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                job_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScrapeJobStatusResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    cancel_scrape_job_api_scrape_jobs__job_id__cancel_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                job_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScrapeJobStatusResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    stream_scrape_job_api_scrape_jobs__job_id__events_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                job_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Server-Sent Events. Each `status` event carries a ScrapeJobStatusResponse without the result; an `end` event follows the terminal status. Fetch the job for the result. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/event-stream": unknown;
                };
            };
            /** @description Job not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_health_api_system_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HealthResponse"];
                };
            };
        };
    };
}
