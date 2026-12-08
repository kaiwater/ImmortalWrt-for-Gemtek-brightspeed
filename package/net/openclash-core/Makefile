#
# OpenClash Meta core (mihomo)
#
# The luci-app-openclash package in the feeds only ships the LuCI frontend; the
# actual proxy core is downloaded at runtime from vernesong/OpenClash.  Ship the
# official aarch64 build in the image so "OpenClash 完整版" works out of the box
# (no first-run download, no GitHub reachability requirement on the router).
#
# The core is pinned to an immutable commit of the OpenClash "core" branch:
#   refs/heads/core @ 261e1995777d4b6e1123a5718fd484a01bab8eab
#   master/meta/clash-linux-arm64.tar.gz
# Bump PKG_VERSION/PKG_SOURCE_URL/PKG_HASH together.
#

include $(TOPDIR)/rules.mk

PKG_NAME:=openclash-core
PKG_VERSION:=2026.10.12
PKG_RELEASE:=1

PKG_SOURCE:=clash-linux-arm64.tar.gz
PKG_SOURCE_URL:=https://raw.githubusercontent.com/vernesong/OpenClash/261e1995777d4b6e1123a5718fd484a01bab8eab/master/meta
PKG_HASH:=aae510c46001b8784b1480be94c3c740db9b387e5419604abaafa4189cd99c6d

PKG_BUILD_DIR:=$(BUILD_DIR)/$(PKG_NAME)-$(PKG_VERSION)

include $(INCLUDE_DIR)/package.mk

define Package/$(PKG_NAME)
  SECTION:=net
  CATEGORY:=Network
  TITLE:=OpenClash Meta (mihomo) core for aarch64
  URL:=https://github.com/vernesong/OpenClash
endef

define Package/$(PKG_NAME)/description
  Official OpenClash Meta (mihomo) core build for aarch64, installed as
  /etc/openclash/core/clash_meta so luci-app-openclash can run without
  downloading a core at runtime.
endef

# The tarball has no top-level directory (it contains only ./clash), so the
# default Build/Prepare would unpack it next to PKG_BUILD_DIR instead of into
# it.  Extract it explicitly.
define Build/Prepare
	mkdir -p $(PKG_BUILD_DIR)
	$(CP) $(DL_DIR)/$(PKG_SOURCE) $(PKG_BUILD_DIR)/
	$(TAR) -xzf $(PKG_BUILD_DIR)/$(PKG_SOURCE) -C $(PKG_BUILD_DIR)
	rm -f $(PKG_BUILD_DIR)/$(PKG_SOURCE)
endef

define Build/Compile
endef

define Package/$(PKG_NAME)/install
	$(INSTALL_DIR) $(1)/etc/openclash/core
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/clash $(1)/etc/openclash/core/clash_meta
endef

$(eval $(call BuildPackage,$(PKG_NAME)))
