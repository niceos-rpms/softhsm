%global _unpackaged_files_terminate_build 1

Name:           softhsm
Version:        2.6.1
Release:        1%{?dist}
Summary:        Software version of a PKCS#11 Hardware Security Module
Summary(ru):    Программная реализация PKCS#11 HSM

License:        BSD-2-Clause
URL:            https://www.opendnssec.org/
Source0:        %{name}-%{version}.tar.gz
Source1:        %{name}-sysusers.conf

Packager:       NICE SOFT GROUP LLC (ООО "НАЙС СОФТ ГРУПП") 5024245440 <niceos@ncsgp.ru>
Vendor:         NiceSOFT
Distribution:   NiceOS.Core
BugURL:         https://bugs.niceos.ru/
VCS:            https://specs.niceos.ru/rmps/%{name}

Patch0001:      https://src.fedoraproject.org/rpms/softhsm/raw/rawhide/f/softhsm-2.6.1-rh1831086-exit.patch
Patch0002:      https://src.fedoraproject.org/rpms/softhsm/raw/rawhide/f/softhsm-openssl3-tests.patch
Patch0003:      https://src.fedoraproject.org/rpms/softhsm/raw/rawhide/f/softhsm-2.6.1-uninitialized.patch
Patch0004:      https://src.fedoraproject.org/rpms/softhsm/raw/rawhide/f/softhsm-prevent-global-deleted-objects-access.patch
Patch0005:      https://src.fedoraproject.org/rpms/softhsm/raw/rawhide/f/softhsm-disable-usage-of-openssl-engines.patch
Patch0006:      https://src.fedoraproject.org/rpms/softhsm/raw/rawhide/f/softhsm-rhbz2337819.patch

BuildRequires:  autoconf
BuildRequires:  automake
BuildRequires:  cppunit-devel
BuildRequires:  gcc-c++
BuildRequires:  libtool
BuildRequires:  make
BuildRequires:  openssl-devel
BuildRequires:  p11-kit-devel
BuildRequires:  pkgconfig
BuildRequires:  sqlite-devel

Requires:       openssl-libs
Requires:       p11-kit

%global _hardened_build 1
%global softhsm_module SoftHSM PKCS #11 Module

# RU: Пакет падает на тестах при включённом LTO — отключаем до выяснения причин.
# EN: Tests fail with LTO enabled — disable LTO until the root cause is understood.
%global _lto_cflags %{nil}

%description
OpenDNSSEC provides a software implementation of a generic cryptographic device
with a PKCS#11 interface, the SoftHSM. SoftHSM is designed to meet the
requirements of OpenDNSSEC, but can also work together with other cryptographic
products because of the PKCS#11 interface.

%description -l ru
SoftHSM — программная реализация универсального криптографического устройства с
интерфейсом PKCS#11. Изначально создавалась для нужд OpenDNSSEC, но может
использоваться и с другими продуктами благодаря стандартному интерфейсу PKCS#11.

%package        devel
Summary:        Development files for softhsm
Summary(ru):    Файлы для разработки softhsm
Requires:       %{name}%{?_isa} = %{version}-%{release}
Requires:       openssl-devel
Requires:       sqlite-devel

%description -n %{name}-devel
The devel package contains header files for developing applications that use %{name}.

%description -l ru -n %{name}-devel
Пакет содержит заголовочные файлы для разработки приложений, использующих %{name}.

%prep
%autosetup -p1 -n SoftHSMv2-%{version}

%build
mkdir -p m4
autoreconf -fiv || autoreconf -fiv

# RU: Убираем добавление подкаталога softhsm к --libdir (поведение апстрима).
# EN: Avoid appending the softhsm subdir to --libdir (upstream behavior).
if grep -q 'full_libdir/softhsm' configure; then
    sed -i 's:full_libdir/softhsm:full_libdir:g' configure
fi

export CFLAGS="%{optflags} -DOPENSSL_NO_ENGINE"
export CXXFLAGS="%{optflags} -DOPENSSL_NO_ENGINE"

%configure \
    --libdir=%{_libdir}/pkcs11 \
    --with-openssl=%{_prefix} \
    --enable-ecc \
    --enable-eddsa \
    --disable-gost \
    --with-migrate \
    --enable-visibility \
    --with-p11-kit=%{_datadir}/p11-kit/modules/ \
    %{nil}

%make_build

%check
for d in crypto data_mgr handle_mgr object_store session_mgr slot_mgr ; do
    %make_build -C src/lib/$d check V=1
done

pushd src/lib/test
%make_build p11test V=1
for t in TokenTests AsymWrapUnwrapTests DigestTests ForkTests \
         InitTests InfoTests SessionTests UserTests RandomTests \
         SignVerifyTests AsymEncryptDecryptTests DeriveTests \
         ObjectTests SymmetricAlgorithmTests ; do
    ./p11test $t
done
popd

%install
%make_install

install -D -m 0644 %{SOURCE1} %{buildroot}%{_sysusersdir}/%{name}.conf

rm -f %{buildroot}%{_sysconfdir}/softhsm2.conf.sample
rm -f %{buildroot}%{_libdir}/pkcs11/*.a

install -d %{buildroot}%{_includedir}/softhsm
cp -p src/lib/*.h %{buildroot}%{_includedir}/softhsm/

install -d %{buildroot}%{_sharedstatedir}/softhsm/tokens

# RU: Оставляем ссылку на имя, используемое в softhsm-1.
# EN: Keep a symlink with the name used by softhsm-1.
install -d %{buildroot}%{_libdir}/softhsm
ln -snf ../pkcs11/libsofthsm2.so %{buildroot}%{_libdir}/softhsm/libsofthsm.so

# RU: NSS ожидает библиотеку в стандартном libdir.
# EN: NSS expects the library in the standard libdir.
( cd %{buildroot}%{_libdir} ; ln -snf pkcs11/libsofthsm2.so libsofthsm2.so )

%pre
%sysusers_create_package %{name} %{SOURCE1}

%post   -p /sbin/ldconfig
%postun -p /sbin/ldconfig

%triggerpostun -- %{name} < 2.0.0
# RU: Миграция баз токенов со старых версий (если остались).
# EN: Migrate token databases from older versions (if any remain).
if [ -f /var/softhsm/slot0.db ]; then
    runuser -g ods ods -c 'softhsm2-migrate --db /var/softhsm/slot0.db --pin 1234 --slot 0' || :
fi

%files
%license LICENSE
%doc NEWS README.md
%config(noreplace) %{_sysconfdir}/softhsm2.conf
%{_bindir}/softhsm2-dump-file
%{_bindir}/softhsm2-keyconv
%{_bindir}/softhsm2-migrate
%{_bindir}/softhsm2-util
%dir %{_libdir}/softhsm
%attr(0755,root,root) %{_libdir}/pkcs11/libsofthsm2.so
%attr(0755,root,root) %{_libdir}/libsofthsm2.so
%attr(0755,root,root) %{_libdir}/softhsm/libsofthsm.so
%attr(0664,root,root) %{_datadir}/p11-kit/modules/softhsm2.module
%attr(0750,ods,ods) %dir %{_sharedstatedir}/softhsm
%attr(1770,ods,ods) %dir %{_sharedstatedir}/softhsm/tokens
%{_mandir}/man*/*softhsm*
%{_sysusersdir}/%{name}.conf

%files -n %{name}-devel
%dir %{_includedir}/softhsm
%{_includedir}/softhsm/*.h

%changelog
* Mon Jan 12 2026 NiceOS Team <niceos@ncsgp.ru> - 2.6.1-1
- Initial build for NiceOS (Первая сборка для НАЙС.ОС)
