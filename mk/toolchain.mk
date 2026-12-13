# Compiler policy. Adapted from Xlm Rose mk/toolchain.mk (3ddb521; see
# PROVENANCE.md): GCC-style drivers only (gcc and clang on Linux and macOS,
# MinGW-w64 gcc and clang on Windows); MSVC is not supported yet.

CC ?= cc
CFLAGS ?= -O2 -g
WARN = -std=c11 -Wall -Wextra -pedantic -Werror -Wshadow -Wstrict-prototypes \
       -Wmissing-prototypes -Wconversion -Wno-sign-conversion
CXX ?= c++
AR ?= ar
CONSUMER_C = $(CC) -std=c11 -Wall -Wextra -pedantic -Werror
CONSUMER_CXX = $(CXX) -x c++ -std=c++11 -Wall -Wextra -pedantic -Werror

# Target platform, from the compiler (cross-builds included): linux, darwin, windows.
CIK_TARGET := $(shell $(CC) -dumpmachine 2>/dev/null)
# GCC reports x86_64-w64-mingw32, clang x86_64-w64-windows-gnu.
ifneq (,$(findstring mingw,$(CIK_TARGET))$(findstring windows,$(CIK_TARGET)))
CIK_OS = windows
else ifneq (,$(findstring darwin,$(CIK_TARGET)))
CIK_OS = darwin
else
CIK_OS = linux
endif
# Apple's clang (its AddressSanitizer hangs at start-up on macOS 26).
CIK_APPLE_CLANG := $(if $(findstring Apple,$(shell $(CC) --version 2>/dev/null | head -1)),1)

# Library objects: position-independent, hidden visibility, so the shared
# library exports only CIK_API functions. The static archive uses the same objects.
ifneq ($(CIK_OS),windows)
LIB_CFLAGS = -fPIC -fvisibility=hidden
endif
THREAD_LIBS = $(if $(filter windows,$(CIK_OS)),,-lpthread)

# Hardening (HARDEN=0 disables). Kept out of CFLAGS so a CFLAGS override (the
# sanitizer targets) does not drop it silently.
HARDEN ?= 1
ifeq ($(HARDEN),1)
ifneq ($(CIK_OS),windows)
HARDEN_CFLAGS = -fstack-protector-strong
endif
ifeq ($(CIK_OS),linux)
HARDEN_CPPFLAGS = -U_FORTIFY_SOURCE -D_FORTIFY_SOURCE=2
PROGRAM_CFLAGS = -fPIE
PROGRAM_LDFLAGS = -pie
LDFLAGS += -Wl,-z,relro,-z,now,-z,noexecstack
endif
endif
