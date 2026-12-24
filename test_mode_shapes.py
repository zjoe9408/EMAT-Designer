import numpy as np
from math import tau

from plate import solve, speeds
from mode_shapes import displacement_shape


PARAMS = [69.0, 0.33, 2700.0]
D_MM = 1.5


def sh_frequency(k_rad_mm, n):
    _, ct = speeds(*PARAMS)
    k = k_rad_mm * 1000.0
    d = D_MM / 1000.0
    omega = ct * np.sqrt(k * k + (n * np.pi / d) ** 2)
    return omega / (tau * 1e6)


def test_sh0_displacement_is_uniform_through_thickness():
    shape = displacement_shape(PARAMS, D_MM, 2.0, sh_frequency(2.0, 0), 'SH0')

    np.testing.assert_allclose(shape['components']['Uy'], np.ones(201), atol=1e-12)
    np.testing.assert_allclose(shape['z_mm'], np.linspace(-D_MM / 2, D_MM / 2, 201))
    assert shape['traction_error'] < 1e-12


def test_a0_displacement_has_antisymmetric_parity_and_free_surfaces():
    data = solve(PARAMS, D_MM, 3.0, cp_max=0)
    k_values, frequencies, _ = data['A0']
    index = len(k_values) // 3
    shape = displacement_shape(PARAMS, D_MM, k_values[index], frequencies[index], 'A0')
    ux = shape['components']['Ux']
    uz = shape['components']['Uz']

    np.testing.assert_allclose(ux[::-1], -ux, atol=1e-10)
    np.testing.assert_allclose(uz[::-1], uz, atol=1e-10)
    assert np.isclose(max(np.max(np.abs(ux)), np.max(np.abs(uz))), 1.0)
    assert shape['traction_error'] < 1e-6
    assert shape['phase_error'] < 1e-6


def test_s0_displacement_has_symmetric_parity_and_free_surfaces():
    data = solve(PARAMS, D_MM, 3.0, cp_max=0)
    k_values, frequencies, _ = data['S0']
    index = len(k_values) // 3
    shape = displacement_shape(PARAMS, D_MM, k_values[index], frequencies[index], 'S0')
    ux = shape['components']['Ux']
    uz = shape['components']['Uz']

    np.testing.assert_allclose(ux[::-1], ux, atol=1e-10)
    np.testing.assert_allclose(uz[::-1], -uz, atol=1e-10)
    assert np.isclose(max(np.max(np.abs(ux)), np.max(np.abs(uz))), 1.0)
    assert shape['traction_error'] < 1e-6
    assert shape['phase_error'] < 1e-6


def test_sh0_dispersion_check_tolerates_large_wavenumber_roundoff():
    from plate import PRESETS
    params = PRESETS['钢（预置）']
    data = solve(params, D_MM, 3.0, cp_max=0)
    k_values, frequencies, _ = data['SH0']
    index = 480
    shape = displacement_shape(params, D_MM, k_values[index], frequencies[index], 'SH0')

    np.testing.assert_allclose(shape['components']['Uy'], np.ones(201), atol=1e-12)
