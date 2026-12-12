// Types for the dial sequence. They live in a header because the
// Arduino build declares every function ahead of the sketch's own
// types, and some functions take these as arguments.

#pragma once
#include <Arduino.h>
#include "sound.h"

// CR_RESOLVED: the name is known and the connection has not been opened.
enum ConnectResult { CR_NONE, CR_PENDING, CR_RESOLVED, CR_OK, CR_REFUSED, CR_UNREACHABLE };
enum DialPhase { DP_NONE, DP_FAST, DP_PRELUDE, DP_RING, DP_HANDSHAKE };
struct Step {
  sound::Kind kind;
  uint16_t f1, f2;
  uint32_t ms;
};
struct ConnectJob {
  String host;
  uint16_t port;
  uint32_t timeoutMs;
  uint32_t generation;
};
