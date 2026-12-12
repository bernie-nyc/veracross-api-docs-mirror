# Glossary

This glossary explains common terms used in the Veracross API documentation and when building an integration. Terms are grouped in roughly the order you'll encounter them while building an integration.

## General Terminology

**API (Application Programming Interface)** — A published way for one application to request data or actions from another application. The Veracross API provides access to school data over HTTP.

**API version** — A version of an API that identifies its contract. The Veracross API uses `/v3/` in the Data API and Files API base URLs to identify version 3. This is the latest supported version.

**Base URL** — The starting address for API requests; the endpoint path is appended to it. Each catalog has its own base URL, and each includes the school route:

- Data API: `https://api.veracross.com/{school_route}/v3`
- Files API: `https://api.veracross.com/{school_route}/v3/files`
- Authorization API: `https://accounts.veracross.com/{school_route}`

<!-- theme: info -->
> Note: The Veracross API is available on `veracross.com`, `veracross.eu`, and `veracross.au` the same as other Veracross services. Integrations should use the TLD otherwise normally used by each school.

**Catalog** — A group of related API reference documentation. Veracross API documentation includes catalogs for the Authorization API, Data API, and Files API.

**Integration** — A connection between Veracross and another application. The other application makes API requests to read or update data in Veracross. The application could be a partner/vendor application published for any school or an internal integration used only at one school.

**Integration partner** — A vendor whose application integrates with Veracross and is used by many schools. Each school that uses a partner's integration has its own OAuth Application linked to that partner, with its own credentials and enabled scopes. An integration a school builds for its own use is an internal integration, not a partner integration.

**OAuth application** — A registered application configured to use the Veracross API. It defines the credentials used to obtain access tokens and must be configured for each school. The OAuth Applications for a school define the integrations that are using the API.

**OAuth Client ID and Client Secret** — The credentials that identify an OAuth Application and authenticate it when requesting an access token. Client IDs are public values. Client Secrets **must** be kept private like a password.

**OpenAPI** — An industry standard format for describing an HTTP API, including its endpoints, operations, parameters, and data. The API reference is generated from an OpenAPI specification file. The OpenAPI spec files for Veracross API catalogs are available from the "Export" menu on the API reference overview page: [Authorization API](../../reference/Authorization-API.yaml), [Data API](../../reference/Data-API.yaml), and [Files API](../../reference/Files-API.yaml).

**Partner Portal** — The Veracross website where integration partners manage their integrations. In the School Integrations section, partners can find the school route and the OAuth Application credentials (Client ID and Client Secret) for each school they work with.

**Sandbox** — A test environment used to test an integration without accessing a live school's data. Schools may optionally purchase a sandbox for their own data. Qualified integration partners may request access to a Veracross API Sandbox.

**School route** — The unique identifier for a school in a Veracross API base URL. Requests must use the route for the school whose data they access. For example, in the URL `https://api.veracross.com/api-sandbox/v3/parents.json`, the school route is `api-sandbox`. This is the same route pattern used by other Veracross apps like Axiom, Portals, etc.

## Access Terminology

**Access token** — A text string sent with API requests to identify the OAuth Application integration and authorize access to endpoint operations. Access tokens are issued for a particular school and have a limited set of scopes. Access tokens **must** be kept private like a password. Refer to the [Access Tokens](./access-tokens.md) page for more information.

**Authentication** — Establishing who or what is making a request. For API requests, this means sending an access token to authenticate the request.

**Authorization** — Determining which actions a request is allowed to perform. Veracross uses OAuth scopes to control access to API operations.

**Authorization code** — A temporary code sent to an integration's redirect URI after a user signs in to Veracross during an SSO login. The integration exchanges it for an access token. Authorization codes are single-use and expire after 10 minutes. Refer to the [Creating an SSO Integration](../guides/creating-an-sso-integration.md) guide for more information.

**Bearer token** — The type of access token the Veracross API uses. The token is sent in the `Authorization` header of each request, after the word `Bearer` and a space: `Authorization: Bearer your-access-token-here`. Anyone who has ("bears") the token can use it, which is why it must be kept private.

**Grant type** — The method an integration uses to get an access token. The Veracross API supports three grant types:

- **Client credentials** — The integration uses its Client ID and Client Secret to get a token for server-to-server access that isn't tied to any user. Data access is limited by the scopes enabled on the OAuth Application, and changes are recorded under the OAuth Application rather than a person.
- **Authorization code** — Used for SSO. A user signs in to Veracross through the integration, and the token acts on behalf of that user, with that user's access.
- **Refresh token** — Renews an access token created with the authorization code grant type, without the user signing in again.

Refer to the [Access Tokens](./access-tokens.md) page for more information.

**ID token** — A JWT returned with the access token when an SSO integration uses the `openid` scope. It contains information about the user who signed in, so the integration doesn't need to make a separate User Info request.

**JWT (JSON Web Token)** — A standard format for a signed token that carries information as JSON. Veracross signs the JWTs it issues, so integrations can verify that a token came from Veracross and wasn't changed.

**OAuth** — An industry standard for granting an integration limited access to an API without sharing a user's password. The Veracross API supports OAuth 2.0.

**OIDC (OpenID Connect)** — An identity layer built on OAuth 2.0, commonly used to authenticate users in an SSO integration.

**Operation Query** — The Axiom Query used by the API to provide access to school data. School staff can view these queries in Axiom on the OAuth Application record, in the Scopes category next to each scope that approves access.

**Redirect URI** — The URL in an integration where Veracross sends users after they sign in during an SSO login. The integration's redirect URI must be registered on the school's OAuth Application record.

**Scope** — A text string that defines a permission that can be granted to an access token. Scopes enable granular data access, often for only a particular operation on API data. For example, `students:list` permits listing students when that scope is enabled for the OAuth Application. Scopes must also be requested by the integration for each access token when created.

**SSO (Single Sign-On)** — A way for a user to log in once and access multiple applications. Veracross supports SSO integrations using OAuth 2.0 or OpenID Connect.

## Request/Response Terminology

**Collection** — A set of records. A collection endpoint returns a list of records, including when the list is empty.

**CRUD** — Short for Create, Read, Update, and Delete—the common set of actions on records. In the Veracross API, these typically correspond to `POST`, `GET`, `PATCH`, and `DELETE` HTTP verbs respectively. The operations available depend on the endpoint.

**Default criteria** — Conditions that the API applies automatically to an endpoint operation. These conditions can affect which records the operation returns. Fields with criteria that are also published as parameters can be overridden when making a request.

**Endpoint** — A URL path in an API that you can send a request to, such as `students` or `academics/subjects`. An endpoint may support one or more **operations**, such as listing or reading record data. Each endpoint has documentation that describes which operations are available.

**Field** — A named piece of data in a record, such as `first_name`. The Veracross API documentation describes the fields that can be included in requests or returned in responses.

**HTTP (Hypertext Transfer Protocol)** — The protocol used to send API requests and receive responses. Veracross API requests must use HTTPS, which is encrypted.

**HTTP method** — The method that indicates what action a request makes on an endpoint. Common methods include `GET` to read, `POST` to create, `PATCH` to update, and `DELETE` to delete.

**HTTP status code** — A number in the response that summarizes the result of a request. For example, a `401` status means the request was unauthorized, a `200` status means success, etc. See the [Errors](./errors.md) page for additional information about error status codes.

**JSON (JavaScript Object Notation)** — A text format for representing structured data. Veracross API request and response bodies use JSON, except where specified differently in the endpoint documentation.

**Operation** — An action supported by an endpoint. This is usually identified by its HTTP method and path. Not every endpoint supports every possible operation. The Veracross API also typically includes the operation in the scope. For example, an access token with the `students:update` scope allows the "update" operation on the "students" endpoint.

**Pagination** — The process of returning a large collection in smaller sets, or pages. Integrations may need to make multiple requests to retrieve all records for an endpoint.

**Query string parameter** — A named key/value pair after `?` in the URL to provide additional information to a request. Parameters should be separated with `&` and should be URL encoded.

**Rate limit** — A restriction on how many requests an integration may make during a period of time. If you exceed the limit, the API may respond with a rate limit error status.

**Record** — A single set of related data, such as one student. A record is often identified by an `id`.

**Request** — An HTTP message sent by a client to the API. It can include a method, URL, headers, and (for some operations) a body containing data.

**Resource** — A single item in an API, often a record identified by an `id` in the request path. A resource endpoint returns one record.

**Response** — An HTTP message returned by the API after a request. It includes an HTTP status code and may include data in its body.

**Revision** — A variant of an API endpoint identified by the `X-API-Revision` header. Integrations should only send this header when working directly with the Veracross Partners team for diagnostics.

**URI/URL** — An address used to locate an API endpoint. A request URL is made from the base URL and endpoint path, and can also include query parameters.

**Value list** — A set of allowed values for a field. When an endpoint includes a field that is a value list type, you can include the value list in the response with the `X-API-Value-Lists: include` header. The available values may differ between schools. Refer to the [Value Lists](./value-lists.md) documentation page for more information.
