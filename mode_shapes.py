"""Analytic through-thickness displacement mode shapes for a free isotropic plate."""
import cmath
import re

import numpy as np

from plate import speeds


def _antisymmetric_lamb(params, d_mm, k_rad_mm, f_mhz, z_mm):
    cl, ct = speeds(*params)
    rho = params[2]
    mu = rho * ct * ct
    lam = rho * (cl * cl - 2 * ct * ct)
    h = d_mm / 2000.0
    z = z_mm / 1000.0
    k = k_rad_mm * 1000.0
    omega = 2 * np.pi * f_mhz * 1e6
    alpha = cmath.sqrt((omega / cl) ** 2 - k * k + 0j)
    beta = cmath.sqrt((omega / ct) ** 2 - k * k + 0j)
    D = k * k - beta * beta

    # Traction-free boundary equations at z=+h for phi=P*sin(alpha*z),
    # psi=Q*cos(beta*z), u=phi_x-psi_z and w=phi_z+psi_x.
    matrix = np.array([
        [D * np.sin(alpha * h), -2j * k * beta * np.sin(beta * h)],
        [2j * k * alpha * np.cos(alpha * h), -D * np.cos(beta * h)],
    ], dtype=complex)
    _, _, vh = np.linalg.svd(matrix)
    P, Q = vh[-1].conj()
    phi = P * np.sin(alpha * z)
    psi = Q * np.cos(beta * z)
    phi_z = P * alpha * np.cos(alpha * z)
    psi_z = -Q * beta * np.sin(beta * z)
    ux = 1j * k * phi - psi_z
    uz = phi_z + 1j * k * psi

    # Remove the 90-degree potential phase and choose a common real phase.
    ux, uz = ux / 1j, uz
    joined = np.concatenate((ux, uz))
    pivot = joined[np.argmax(np.abs(joined))]
    phase = pivot / abs(pivot)
    ux, uz = ux / phase, uz / phase
    phase_error = float(np.max(np.abs(np.concatenate((ux.imag, uz.imag)))) /
                        max(np.max(np.abs(joined)), np.finfo(float).tiny))
    scale = max(np.max(np.abs(ux.real)), np.max(np.abs(uz.real)))

    strain_xx = 1j * k * (ux * 1j)
    strain_zz = -alpha * alpha * (phi / phase) + 1j * k * (psi_z / phase)
    gamma_xz = 2j * k * (phi_z / phase) - D * (psi / phase)
    sigma_zz = lam * strain_xx + (lam + 2 * mu) * strain_zz
    sigma_xz = mu * gamma_xz
    stress_scale = max(np.max(np.abs(sigma_zz)), np.max(np.abs(sigma_xz)), np.finfo(float).tiny)
    surface = max(np.max(np.abs(sigma_zz[[0, -1]])), np.max(np.abs(sigma_xz[[0, -1]])))
    return {
        'z_mm': z_mm,
        'components': {'Ux': ux.real / scale, 'Uz': uz.real / scale},
        'traction_error': float(surface / stress_scale),
        'phase_error': phase_error,
    }


def _symmetric_lamb(params, d_mm, k_rad_mm, f_mhz, z_mm):
    cl, ct = speeds(*params)
    rho = params[2]
    mu = rho * ct * ct
    lam = rho * (cl * cl - 2 * ct * ct)
    h = d_mm / 2000.0
    z = z_mm / 1000.0
    k = k_rad_mm * 1000.0
    omega = 2 * np.pi * f_mhz * 1e6
    alpha = cmath.sqrt((omega / cl) ** 2 - k * k + 0j)
    beta = cmath.sqrt((omega / ct) ** 2 - k * k + 0j)
    D = k * k - beta * beta

    matrix = np.array([
        [D * np.cos(alpha * h), 2j * k * beta * np.cos(beta * h)],
        [-2j * k * alpha * np.sin(alpha * h), -D * np.sin(beta * h)],
    ], dtype=complex)
    _, _, vh = np.linalg.svd(matrix)
    P, Q = vh[-1].conj()
    phi = P * np.cos(alpha * z)
    psi = Q * np.sin(beta * z)
    phi_z = -P * alpha * np.sin(alpha * z)
    psi_z = Q * beta * np.cos(beta * z)
    ux = 1j * k * phi - psi_z
    uz = phi_z + 1j * k * psi

    ux, uz = ux / 1j, uz
    joined = np.concatenate((ux, uz))
    pivot = joined[np.argmax(np.abs(joined))]
    phase = pivot / abs(pivot)
    ux, uz = ux / phase, uz / phase
    phase_error = float(np.max(np.abs(np.concatenate((ux.imag, uz.imag)))) /
                        max(np.max(np.abs(joined)), np.finfo(float).tiny))
    scale = max(np.max(np.abs(ux.real)), np.max(np.abs(uz.real)))

    strain_xx = 1j * k * (ux * 1j)
    strain_zz = -alpha * alpha * (phi / phase) + 1j * k * (psi_z / phase)
    gamma_xz = 2j * k * (phi_z / phase) - D * (psi / phase)
    sigma_zz = lam * strain_xx + (lam + 2 * mu) * strain_zz
    sigma_xz = mu * gamma_xz
    stress_scale = max(np.max(np.abs(sigma_zz)), np.max(np.abs(sigma_xz)), np.finfo(float).tiny)
    surface = max(np.max(np.abs(sigma_zz[[0, -1]])), np.max(np.abs(sigma_xz[[0, -1]])))
    return {
        'z_mm': z_mm,
        'components': {'Ux': ux.real / scale, 'Uz': uz.real / scale},
        'traction_error': float(surface / stress_scale),
        'phase_error': phase_error,
    }


def displacement_shape(params, d_mm, k_rad_mm, f_mhz, mode, nz=201):
    """Return normalized, signed displacement amplitudes through the plate thickness."""
    if nz < 3:
        raise ValueError('厚度采样点数至少为 3')
    z_mm = np.linspace(-d_mm / 2, d_mm / 2, nz)
    match = re.match(r'^SH(\d+)', mode)
    if not match:
        if re.match(r'^A\d+', mode):
            return _antisymmetric_lamb(params, d_mm, k_rad_mm, f_mhz, z_mm)
        if re.match(r'^S\d+', mode):
            return _symmetric_lamb(params, d_mm, k_rad_mm, f_mhz, z_mm)
        raise ValueError('无法识别模态类型')
    n = int(match.group(1))
    d = d_mm / 1000.0
    z = z_mm / 1000.0
    _, ct = speeds(*params)
    k = k_rad_mm * 1000.0
    omega = 2 * np.pi * f_mhz * 1e6
    beta2 = (omega / ct) ** 2 - k * k
    expected = (n * np.pi / d) ** 2
    roundoff = 32 * np.finfo(float).eps * max((omega / ct) ** 2, k * k, 1.0)
    tolerance = 1e-5 * max(1.0, abs(expected)) + roundoff
    if abs(beta2 - expected) > tolerance:
        raise ValueError('所选频率、波数与 SH 模态不一致')
    uy = np.cos(n * np.pi * (z + d / 2) / d)
    mu = params[2] * ct * ct
    sigma_yz = -mu * n * np.pi / d * np.sin(n * np.pi * (z + d / 2) / d)
    scale = max(1.0, float(np.max(np.abs(sigma_yz))))
    traction_error = float(max(abs(sigma_yz[0]), abs(sigma_yz[-1])) / scale)
    uy /= np.max(np.abs(uy))
    return {
        'z_mm': z_mm,
        'components': {'Uy': uy},
        'traction_error': traction_error,
        'phase_error': 0.0,
    }
