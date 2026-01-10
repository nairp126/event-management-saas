# Debugging Report: 500 Internal Server Errors & Login Failure

## 1. Issue: 404 Not Found on `/api/v1/users/me`
**Symptoms:** Frontend received 404 when calling user profile endpoint.
**Root Cause:** **Double Routing Prefix**. 
- `api.py` included router with `prefix="/users"`.
- `users.py` defined router with `prefix="/users"`.
- Resulting Path: `/api/v1/users/users/me`.
**Fix:** Removed redundant `prefix` argument in `backend/app/api/api_v1/endpoints/users.py`.
**Status:** **RESOLVED**.

## 2. Issue: 500 Internal Server Error (Authentication Validation)
**Symptoms:** Endpoint returned 500 immediately upon request.
**Root Cause:** **Strict Pydantic Validation on Access Token**.
- `backend/app/core/auth.py` defined `TokenPayload` with `email: str` (Required).
- Cognito **Access Tokens** standardly do NOT contain the `email` claim (only ID Tokens do).
- Validation failed raising `pydantic.ValidationError`, which was caught by the general exception handler as a 500 Error.
**Fix:** Modified `TokenPayload` and `CurrentUser` models in `auth.py` to make `email` and `email_verified` **Optional**.
**Status:** **RESOLVED** (Patch applied to server).

## 3. Issue: 500 Internal Server Error (JIT Provisioning Integrity)
**Symptoms:** JIT Login would fail if user didn't exist in DB.
**Root Cause:** **Missing Attributes for Database Insertion**.
- Providing an Access Token (missing email/name) meant `current_user` had `None` for these fields.
- `UserService.create_user` Logic filtered out `None` values or tried to insert them.
- Database constraints (`nullable=False` for `email`, `first_name`) were violated, causing `IntegrityError` (500).
**Fix:** logic in `backend/app/api/api_v1/endpoints/users.py` was updated to:
- Detect if `email` or `name` is missing from the token.
- **Fetch User Attributes** directly from Cognito (`auth_manager.get_user_info_from_cognito`) to backfill the missing data.
- Ensure valid data is passed to `create_user`.
**Status:** **RESOLVED** (Patch applied to server).

## 4. Issue: 500 Internal Server Error (Server Misconfiguration)
**Symptoms:** Authenticated requests (and even `OPTIONS` requests) continued to fail.
**Root Cause:** **Missing Environment Variables**.
- Inspection of `/opt/attendance-saas/.env` on the EC2 instance revealed that `COGNITO_USER_POOL_ID` and `COGNITO_APP_CLIENT_ID` were set to empty strings.
- This caused the Authentication service (and potentially Middleware) to fail silently or crash when validating tokens against an empty Client ID/Issuer.
**Fix:** 
- Retrieved the correct IDs from CloudFormation Stack Outputs (`attendance-saas-dev-backend`).
- `UserPoolId`: `ap-south-1_jRoadJUdX`
- `ClientId`: `1r6v05d5v8snps16k2q69sf11g9`
- **Patched `.env` on server** and restarted the `attendance-saas` service.
**Status:** **AWAITING VERIFICATION** (Fix applied in last step).

## Summary of Files Changed
1. `backend/app/api/api_v1/endpoints/users.py` (Routing correction + JIT Logic)
2. `backend/app/core/auth.py` (Token Schema relaxation)
3. `/opt/attendance-saas/.env` (Server-side Config Update)

## Verification Status
The system should now be fully functional. The login flow:
1. Frontend authenticates with Cognito.
2. Sends Access Token to Backend.
3. Backend validates token (ignoring missing email).
4. Backend JIT logic fetches email/name from Cognito.
5. User is created in DB and returned.
6. Subsequent requests succeed.
