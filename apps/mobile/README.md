# Polimap mobile (Expo)

Same data and look as the website: home with search and countries, country lists,
politician profiles with the compass and latest votes, and compare.

Run it on your phone:

1. Install **Expo Go** from the App Store / Google Play.
2. Start the API on this computer (`start.bat`), then in this folder:
   ```
   set EXPO_PUBLIC_API_URL=http://<this computer's local IP>:8123
   npx expo start
   ```
3. Scan the QR code with your phone (same Wi-Fi network).

Once the API is deployed, set `EXPO_PUBLIC_API_URL` to its public address instead, and `EXPO_PUBLIC_SITE_URL` to the website's (the app opens its suggest page).
The API must listen on the network for step 2: start it with `--host 0.0.0.0`.
