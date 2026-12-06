#!/bin/sh
set -eu

if MEETINGNOTES_NEW_USER_EMAIL='w05-test@example.test' \
   MEETINGNOTES_NEW_USER_PASSWORD='W05-Test!2026' \
   dotnet MeetingNotesAPI.dll --create-user; then
    echo 'W05 test account created.'
else
    result=$?
    # The account already exists after the first start with this volume.
    if [ "$result" -ne 3 ]; then
        exit "$result"
    fi
fi

exec dotnet MeetingNotesAPI.dll "$@"
