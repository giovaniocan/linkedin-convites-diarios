#!/bin/bash
# Para os convites automaticos e o vigia. Seus dados ficam em ~/LinkedInConvites (apague a pasta se quiser).
for r in linkedin-convites linkedin-convites-vigia; do
  PLIST="$HOME/Library/LaunchAgents/com.$(whoami).$r.plist"
  launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null || true
  rm -f "$PLIST"
done
echo "Automacao e vigia desligados."
