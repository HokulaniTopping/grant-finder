-- migrate:up

-- The login role Cloud Run connects as. It can only do what the app does:
-- read grants, create organizations, save grants, and change a saved grant's
-- status. It cannot delete anything, change grants, or change the schema.
--
-- Created here without a password. Set one in the Neon SQL editor (see
-- docs/DEPLOY.md), so the password never appears in Git. A role made in the
-- Neon console would join neon_superuser, which is far more than the app needs.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'grant_finder_app') THEN
        CREATE ROLE grant_finder_app NOLOGIN;
    END IF;
END
$$;

GRANT USAGE ON SCHEMA public TO grant_finder_app;

-- Grant listings and their lists: read only.
GRANT SELECT ON grants, grant_islands, grant_org_types, grant_focus_areas,
    grant_funding_uses, focus_areas, funding_uses TO grant_finder_app;

-- Profiles: created once, then read through the private link.
GRANT SELECT, INSERT ON organizations, organization_focus_areas, organization_needs
    TO grant_finder_app;

-- Tracker: save a grant, then change only its status.
GRANT SELECT, INSERT ON saved_grants TO grant_finder_app;
GRANT UPDATE (status, updated_at) ON saved_grants TO grant_finder_app;

-- New rows in identity columns draw from these sequences.
GRANT USAGE ON SEQUENCE organizations_id_seq, saved_grants_id_seq TO grant_finder_app;

-- migrate:down
