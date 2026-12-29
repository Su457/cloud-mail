// An independent frontend on the configured QuickMail subdomain. API requests
// stay same-origin; no session tokens are shared between the two sites.
export const isQuickMail = window.location.hostname.split('.')[0] === 'quickmail'
