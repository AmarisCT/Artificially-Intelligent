# Reader accounts: setup

The account feature is built but stays hidden until `accounts/config.json` has a Supabase URL and anon key.

1. Create a free project at https://supabase.com (any name, pick a region near your readers).
2. SQL Editor -> New query -> paste all of `accounts/setup.sql` -> Run.
3. Authentication -> URL Configuration:
   - Site URL: `https://amarisct.github.io/Artificially-Intelligent/`
   - Redirect URLs: add the same address.
4. Authentication -> Providers -> Email: keep "Confirm email" ON (readers confirm their address before signing in).
5. Authentication -> Emails (optional): set a custom sender or SMTP so confirmation mail does not come from Supabase's shared sender, which is rate limited.
6. Project Settings -> API: copy the **Project URL** and the **anon / public** key into `accounts/config.json`:
   `{ "url": "https://xxxx.supabase.co", "anonKey": "eyJ..." }`
   The anon key is meant to be public. Never put the `service_role` key anywhere in this repo.
7. Commit. The "Sign in" button appears in the menu.

Newsletter list (confirmed addresses that opted in), run in the SQL Editor:

    select u.email from public.profiles p join auth.users u on u.id = p.id
    where p.newsletter and u.email_confirmed_at is not null;
