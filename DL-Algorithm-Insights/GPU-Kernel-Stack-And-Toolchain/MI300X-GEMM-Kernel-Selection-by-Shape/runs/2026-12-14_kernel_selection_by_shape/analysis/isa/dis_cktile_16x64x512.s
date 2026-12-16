
analysis/isa/module_gemm_a8w8_blockscale_bpreshuffle_cktile_42.hsaco:	file format elf64-amdgpu

Disassembly of section .text:

000000000003bc00 <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_>:
	s_load_dwordx4 s[12:15], s[0:1], 0x30                      // 00000003BC00: C00A0300 00000030
	s_load_dword s30, s[0:1], 0x5c                             // 00000003BC08: C0020780 0000005C
	s_waitcnt lgkmcnt(0)                                       // 00000003BC10: BF8CC07F
	s_add_i32 s4, s13, 63                                      // 00000003BC14: 8104BF0D
	s_ashr_i32 s5, s4, 31                                      // 00000003BC18: 90059F04
	s_lshr_b32 s5, s5, 26                                      // 00000003BC1C: 8F059A05
	s_add_i32 s4, s4, s5                                       // 00000003BC20: 81040504
	s_ashr_i32 s6, s4, 6                                       // 00000003BC24: 90068604
	s_abs_i32 s8, s6                                           // 00000003BC28: BE883006
	v_cvt_f32_u32_e32 v1, s8                                   // 00000003BC2C: 7E020C08
	s_getpc_b64 s[4:5]                                         // 00000003BC30: BE841C00
	s_add_u32 s4, s4, 0x1a79c                                  // 00000003BC34: 8004FF04 0001A79C
	s_addc_u32 s5, s5, 0                                       // 00000003BC3C: 8205FF05 00000000
	v_mov_b32_e32 v2, 0                                        // 00000003BC44: 7E040280
	v_rcp_iflag_f32_e32 v1, v1                                 // 00000003BC48: 7E024701
	s_abs_i32 s7, s2                                           // 00000003BC4C: BE873002
	v_mov_b32_e32 v3, s13                                      // 00000003BC50: 7E06020D
	global_store_dword v2, v3, s[4:5]                          // 00000003BC54: DC708000 00040302
	v_mul_f32_e32 v1, 0x4f7ffffe, v1                           // 00000003BC5C: 0A0202FF 4F7FFFFE
	v_cvt_u32_f32_e32 v1, v1                                   // 00000003BC64: 7E020F01
	s_xor_b32 s4, s2, s6                                       // 00000003BC68: 88040602
	s_ashr_i32 s4, s4, 31                                      // 00000003BC6C: 90049F04
	s_sub_i32 s9, 0, s8                                        // 00000003BC70: 81890880
	v_readfirstlane_b32 s5, v1                                 // 00000003BC74: 7E0A0501
	s_mul_i32 s9, s9, s5                                       // 00000003BC78: 92090509
	s_mul_hi_u32 s9, s5, s9                                    // 00000003BC7C: 96090905
	s_add_i32 s5, s5, s9                                       // 00000003BC80: 81050905
	s_mul_hi_u32 s5, s7, s5                                    // 00000003BC84: 96050507
	s_mul_i32 s9, s5, s8                                       // 00000003BC88: 92090805
	s_add_i32 s10, s5, 1                                       // 00000003BC8C: 810A8105
	s_sub_i32 s7, s7, s9                                       // 00000003BC90: 81870907
	s_sub_i32 s9, s7, s8                                       // 00000003BC94: 81890807
	s_cmp_ge_u32 s7, s8                                        // 00000003BC98: BF090807
	s_cselect_b32 s5, s10, s5                                  // 00000003BC9C: 8505050A
	s_cselect_b32 s9, s9, s7                                   // 00000003BCA0: 85090709
	s_add_i32 s7, s5, 1                                        // 00000003BCA4: 81078105
	s_cmp_ge_u32 s9, s8                                        // 00000003BCA8: BF090809
	s_cselect_b32 s5, s7, s5                                   // 00000003BCAC: 85050507
	s_xor_b32 s5, s5, s4                                       // 00000003BCB0: 88050405
	s_sub_i32 s31, s5, s4                                      // 00000003BCB4: 819F0405
	s_mul_i32 s33, s31, s6                                     // 00000003BCB8: 9221061F
	s_cmp_lt_i32 s30, 1                                        // 00000003BCBC: BF04811E
	s_mov_b32 s6, s14                                          // 00000003BCC0: BE86000E
	s_cbranch_scc1 32                                          // 00000003BCC4: BF850020 <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_+0x148>
	s_lshl_b32 s4, s30, 6                                      // 00000003BCC8: 8E04861E
	s_abs_i32 s7, s4                                           // 00000003BCCC: BE873004
	v_cvt_f32_u32_e32 v1, s7                                   // 00000003BCD0: 7E020C07
	s_add_i32 s6, s14, s4                                      // 00000003BCD4: 8106040E
	v_rcp_iflag_f32_e32 v1, v1                                 // 00000003BCD8: 7E024701
	s_add_i32 s5, s6, -1                                       // 00000003BCDC: 8105C106
	s_sub_i32 s6, 1, s6                                        // 00000003BCE0: 81860681
	s_sub_i32 s8, 0, s7                                        // 00000003BCE4: 81880780
	v_mul_f32_e32 v1, 0x4f7ffffe, v1                           // 00000003BCE8: 0A0202FF 4F7FFFFE
	v_cvt_u32_f32_e32 v1, v1                                   // 00000003BCF0: 7E020F01
	s_xor_b32 s4, s5, s4                                       // 00000003BCF4: 88040405
	s_max_i32 s6, s5, s6                                       // 00000003BCF8: 84060605
	s_ashr_i32 s4, s4, 31                                      // 00000003BCFC: 90049F04
	v_readfirstlane_b32 s5, v1                                 // 00000003BD00: 7E0A0501
	s_mul_i32 s8, s8, s5                                       // 00000003BD04: 92080508
	s_mul_hi_u32 s8, s5, s8                                    // 00000003BD08: 96080805
	s_add_i32 s5, s5, s8                                       // 00000003BD0C: 81050805
	s_mul_hi_u32 s5, s6, s5                                    // 00000003BD10: 96050506
	s_mul_i32 s8, s5, s7                                       // 00000003BD14: 92080705
	s_add_i32 s9, s5, 1                                        // 00000003BD18: 81098105
	s_sub_i32 s6, s6, s8                                       // 00000003BD1C: 81860806
	s_sub_i32 s8, s6, s7                                       // 00000003BD20: 81880706
	s_cmp_ge_u32 s6, s7                                        // 00000003BD24: BF090706
	s_cselect_b32 s5, s9, s5                                   // 00000003BD28: 85050509
	s_cselect_b32 s8, s8, s6                                   // 00000003BD2C: 85080608
	s_add_i32 s6, s5, 1                                        // 00000003BD30: 81068105
	s_cmp_ge_u32 s8, s7                                        // 00000003BD34: BF090708
	s_cselect_b32 s5, s6, s5                                   // 00000003BD38: 85050506
	s_xor_b32 s5, s5, s4                                       // 00000003BD3C: 88050405
	s_sub_i32 s4, s5, s4                                       // 00000003BD40: 81840405
	s_lshl_b32 s6, s4, 6                                       // 00000003BD44: 8E068604
	s_add_i32 s4, s30, -1                                      // 00000003BD48: 8104C11E
	s_cmp_ge_u32 s3, s4                                        // 00000003BD4C: BF090403
	s_mul_i32 s29, s6, s3                                      // 00000003BD50: 921D0306
	s_cbranch_scc0 7                                           // 00000003BD54: BF840007 <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_+0x174>
	s_mul_i32 s3, s6, s4                                       // 00000003BD58: 92030406
	s_sub_i32 s3, s14, s3                                      // 00000003BD5C: 8183030E
	s_load_dwordx2 s[24:25], s[0:1], 0x40                      // 00000003BD60: C0060600 00000040
	s_mov_b64 vcc, exec                                        // 00000003BD68: BEEA017E
	s_cbranch_execz 4                                          // 00000003BD6C: BF880004 <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_+0x180>
	s_branch 4                                                 // 00000003BD70: BF820004 <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_+0x184>
	s_load_dwordx2 s[24:25], s[0:1], 0x40                      // 00000003BD74: C0060600 00000040
	s_mov_b64 vcc, 0                                           // 00000003BD7C: BEEA0180
	s_mov_b32 s3, s6                                           // 00000003BD80: BE830006
	s_load_dwordx2 s[18:19], s[0:1], 0x50                      // 00000003BD84: C0060480 00000050
	s_ashr_i32 s34, s29, 31                                    // 00000003BD8C: 90229F1D
	s_lshr_b32 s4, s34, 25                                     // 00000003BD90: 8F049922
	s_add_i32 s4, s29, s4                                      // 00000003BD94: 8104041D
	s_ashr_i32 s28, s4, 7                                      // 00000003BD98: 901C8704
	s_ashr_i32 s4, s14, 31                                     // 00000003BD9C: 90049F0E
	s_lshr_b32 s4, s4, 26                                      // 00000003BDA0: 8F049A04
	s_add_i32 s4, s14, s4                                      // 00000003BDA4: 8104040E
	s_lshl_b32 s4, s4, 4                                       // 00000003BDA8: 8E048404
	s_and_b32 s26, s4, 0xfffffc00                              // 00000003BDAC: 861AFF04 FFFFFC00
	s_mul_hi_i32 s17, s14, s13                                 // 00000003BDB4: 96910D0E
	s_mul_i32 s16, s14, s13                                    // 00000003BDB8: 92100D0E
	s_ashr_i32 s27, s26, 31                                    // 00000003BDBC: 901B9F1A
	s_or_b64 s[4:5], s[16:17], s[26:27]                        // 00000003BDC0: 87841A10
	s_mov_b32 s4, 0                                            // 00000003BDC4: BE840080
	s_cmp_lg_u64 s[4:5], 0                                     // 00000003BDC8: BF138004
	s_cbranch_scc0 1293                                        // 00000003BDCC: BF84050D <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_+0x1604>
	s_ashr_i32 s4, s27, 31                                     // 00000003BDD0: 90049F1B
	s_mov_b32 s5, s4                                           // 00000003BDD4: BE850004
	s_add_u32 s6, s26, s4                                      // 00000003BDD8: 8006041A
	s_addc_u32 s7, s27, s4                                     // 00000003BDDC: 8207041B
	s_xor_b64 s[6:7], s[6:7], s[4:5]                           // 00000003BDE0: 88860406
	v_cvt_f32_u32_e32 v1, s6                                   // 00000003BDE4: 7E020C06
	v_cvt_f32_u32_e32 v2, s7                                   // 00000003BDE8: 7E040C07
	v_fmamk_f32 v1, v2, 0x4f800000, v1                         // 00000003BDEC: 2E020302 4F800000
	v_rcp_f32_e32 v1, v1                                       // 00000003BDF4: 7E024501
	s_nop 0                                                    // 00000003BDF8: BF800000
	v_mul_f32_e32 v1, 0x5f7ffffc, v1                           // 00000003BDFC: 0A0202FF 5F7FFFFC
	v_mul_f32_e32 v2, 0x2f800000, v1                           // 00000003BE04: 0A0402FF 2F800000
	v_trunc_f32_e32 v2, v2                                     // 00000003BE0C: 7E043902
	v_fmamk_f32 v1, v2, 0xcf800000, v1                         // 00000003BE10: 2E020302 CF800000
	v_cvt_u32_f32_e32 v2, v2                                   // 00000003BE18: 7E040F02
	v_cvt_u32_f32_e32 v1, v1                                   // 00000003BE1C: 7E020F01
	s_sub_u32 s35, 0, s6                                       // 00000003BE20: 80A30680
	s_subb_u32 s22, 0, s7                                      // 00000003BE24: 82960780
	v_readfirstlane_b32 s10, v2                                // 00000003BE28: 7E140502
	v_readfirstlane_b32 s8, v1                                 // 00000003BE2C: 7E100501
	s_mul_i32 s11, s35, s10                                    // 00000003BE30: 920B0A23
	s_mul_i32 s9, s22, s8                                      // 00000003BE34: 92090816
	s_mul_hi_u32 s14, s35, s8                                  // 00000003BE38: 960E0823
	s_add_i32 s14, s14, s11                                    // 00000003BE3C: 810E0B0E
	s_add_i32 s14, s14, s9                                     // 00000003BE40: 810E090E
	s_mul_hi_u32 s9, s8, s14                                   // 00000003BE44: 96090E08
	s_mul_i32 s11, s8, s14                                     // 00000003BE48: 920B0E08
	s_mul_i32 s27, s35, s8                                     // 00000003BE4C: 921B0823
	s_mul_hi_u32 s23, s8, s27                                  // 00000003BE50: 96171B08
	s_add_u32 s36, s23, s11                                    // 00000003BE54: 80240B17
	s_addc_u32 s23, 0, s9                                      // 00000003BE58: 82170980
	s_mul_hi_u32 s11, s10, s14                                 // 00000003BE5C: 960B0E0A
	s_mul_hi_u32 s9, s10, s27                                  // 00000003BE60: 96091B0A
	s_mul_i32 s27, s10, s27                                    // 00000003BE64: 921B1B0A
	s_add_u32 s27, s36, s27                                    // 00000003BE68: 801B1B24
	s_addc_u32 s9, s23, s9                                     // 00000003BE6C: 82090917
	s_addc_u32 s11, s11, 0                                     // 00000003BE70: 820B800B
	s_mul_i32 s14, s10, s14                                    // 00000003BE74: 920E0E0A
	s_add_u32 s9, s9, s14                                      // 00000003BE78: 80090E09
	s_addc_u32 s11, 0, s11                                     // 00000003BE7C: 820B0B80
	s_add_u32 s14, s8, s9                                      // 00000003BE80: 800E0908
	s_cselect_b64 s[8:9], -1, 0                                // 00000003BE84: 858880C1
	s_cmp_lg_u64 s[8:9], 0                                     // 00000003BE88: BF138008
	s_addc_u32 s10, s10, s11                                   // 00000003BE8C: 820A0B0A
	s_mul_i32 s8, s35, s10                                     // 00000003BE90: 92080A23
	s_mul_hi_u32 s11, s35, s14                                 // 00000003BE94: 960B0E23
	s_add_i32 s11, s11, s8                                     // 00000003BE98: 810B080B
	s_mul_i32 s8, s22, s14                                     // 00000003BE9C: 92080E16
	s_add_i32 s11, s11, s8                                     // 00000003BEA0: 810B080B
	s_mul_hi_u32 s9, s10, s11                                  // 00000003BEA4: 96090B0A
	s_mul_i32 s35, s35, s14                                    // 00000003BEA8: 92230E23
	s_mul_hi_u32 s8, s10, s35                                  // 00000003BEAC: 9608230A
	s_mul_i32 s23, s10, s35                                    // 00000003BEB0: 9217230A
	s_mul_hi_u32 s22, s14, s11                                 // 00000003BEB4: 96160B0E
	s_mul_i32 s27, s14, s11                                    // 00000003BEB8: 921B0B0E
	s_mul_hi_u32 s35, s14, s35                                 // 00000003BEBC: 9623230E
	s_add_u32 s27, s35, s27                                    // 00000003BEC0: 801B1B23
	s_addc_u32 s22, 0, s22                                     // 00000003BEC4: 82161680
	s_add_u32 s23, s27, s23                                    // 00000003BEC8: 8017171B
	s_addc_u32 s8, s22, s8                                     // 00000003BECC: 82080816
	s_addc_u32 s9, s9, 0                                       // 00000003BED0: 82098009
	s_mul_i32 s11, s10, s11                                    // 00000003BED4: 920B0B0A
	s_add_u32 s8, s8, s11                                      // 00000003BED8: 80080B08
	s_addc_u32 s11, 0, s9                                      // 00000003BEDC: 820B0980
	s_add_u32 s27, s14, s8                                     // 00000003BEE0: 801B080E
	s_cselect_b64 s[8:9], -1, 0                                // 00000003BEE4: 858880C1
	s_cmp_lg_u64 s[8:9], 0                                     // 00000003BEE8: BF138008
	s_addc_u32 s22, s10, s11                                   // 00000003BEEC: 82160B0A
	s_ashr_i32 s8, s17, 31                                     // 00000003BEF0: 90089F11
	s_mov_b32 s9, s8                                           // 00000003BEF4: BE890008
	s_add_u32 s10, s16, s8                                     // 00000003BEF8: 800A0810
	s_addc_u32 s11, s17, s8                                    // 00000003BEFC: 820B0811
	s_xor_b64 s[10:11], s[10:11], s[8:9]                       // 00000003BF00: 888A080A
	s_mul_hi_u32 s14, s10, s22                                 // 00000003BF04: 960E160A
	s_mul_i32 s17, s10, s22                                    // 00000003BF08: 9211160A
	s_mul_hi_u32 s23, s10, s27                                 // 00000003BF0C: 96171B0A
	s_add_u32 s35, s23, s17                                    // 00000003BF10: 80231117
	s_addc_u32 s23, 0, s14                                     // 00000003BF14: 82170E80
	s_mul_hi_u32 s17, s11, s22                                 // 00000003BF18: 9611160B
	s_mul_hi_u32 s14, s11, s27                                 // 00000003BF1C: 960E1B0B
	s_mul_i32 s27, s11, s27                                    // 00000003BF20: 921B1B0B
	s_add_u32 s27, s35, s27                                    // 00000003BF24: 801B1B23
	s_addc_u32 s14, s23, s14                                   // 00000003BF28: 820E0E17
	s_addc_u32 s17, s17, 0                                     // 00000003BF2C: 82118011
	s_mul_i32 s22, s11, s22                                    // 00000003BF30: 9216160B
	s_add_u32 s14, s14, s22                                    // 00000003BF34: 800E160E
	s_addc_u32 s27, 0, s17                                     // 00000003BF38: 821B1180
	s_mul_i32 s17, s6, s27                                     // 00000003BF3C: 92111B06
	s_mul_hi_u32 s38, s6, s14                                  // 00000003BF40: 96260E06
	s_add_i32 s38, s38, s17                                    // 00000003BF44: 81261126
	s_mul_i32 s17, s7, s14                                     // 00000003BF48: 92110E07
	s_add_i32 s38, s38, s17                                    // 00000003BF4C: 81261126
	s_sub_i32 s17, s11, s38                                    // 00000003BF50: 8191260B
	s_mul_i32 s22, s6, s14                                     // 00000003BF54: 92160E06
	s_sub_u32 s35, s10, s22                                    // 00000003BF58: 80A3160A
	s_cselect_b64 s[22:23], -1, 0                              // 00000003BF5C: 859680C1
	s_cmp_lg_u64 s[22:23], 0                                   // 00000003BF60: BF138016
	s_subb_u32 s10, s17, s7                                    // 00000003BF64: 828A0711
	s_sub_u32 s17, s35, s6                                     // 00000003BF68: 80910623
	s_cselect_b64 s[36:37], -1, 0                              // 00000003BF6C: 85A480C1
	s_cmp_lg_u64 s[36:37], 0                                   // 00000003BF70: BF138024
	s_subb_u32 s36, s10, 0                                     // 00000003BF74: 82A4800A
	s_cmp_ge_u32 s36, s7                                       // 00000003BF78: BF090724
	s_cselect_b32 s10, -1, 0                                   // 00000003BF7C: 850A80C1
	s_cmp_ge_u32 s17, s6                                       // 00000003BF80: BF090611
	s_cselect_b32 s17, -1, 0                                   // 00000003BF84: 851180C1
	s_cmp_eq_u32 s36, s7                                       // 00000003BF88: BF060724
	s_cselect_b32 s39, s17, s10                                // 00000003BF8C: 85270A11
	s_add_u32 s10, s14, 1                                      // 00000003BF90: 800A810E
	s_addc_u32 s17, s27, 0                                     // 00000003BF94: 8211801B
	s_add_u32 s37, s14, 2                                      // 00000003BF98: 8025820E
	s_addc_u32 s36, s27, 0                                     // 00000003BF9C: 8224801B
	s_cmp_lg_u32 s39, 0                                        // 00000003BFA0: BF078027
	s_cselect_b32 s10, s37, s10                                // 00000003BFA4: 850A0A25
	s_cselect_b32 s17, s36, s17                                // 00000003BFA8: 85111124
	s_cmp_lg_u64 s[22:23], 0                                   // 00000003BFAC: BF138016
	s_subb_u32 s22, s11, s38                                   // 00000003BFB0: 8296260B
	s_cmp_ge_u32 s22, s7                                       // 00000003BFB4: BF090716
	s_cselect_b32 s11, -1, 0                                   // 00000003BFB8: 850B80C1
	s_cmp_ge_u32 s35, s6                                       // 00000003BFBC: BF090623
	s_cselect_b32 s6, -1, 0                                    // 00000003BFC0: 850680C1
	s_cmp_eq_u32 s22, s7                                       // 00000003BFC4: BF060716
	s_cselect_b32 s6, s6, s11                                  // 00000003BFC8: 85060B06
	s_cmp_lg_u32 s6, 0                                         // 00000003BFCC: BF078006
	s_cselect_b32 s7, s17, s27                                 // 00000003BFD0: 85071B11
	s_cselect_b32 s6, s10, s14                                 // 00000003BFD4: 85060E0A
	s_xor_b64 s[4:5], s[8:9], s[4:5]                           // 00000003BFD8: 88840408
	s_xor_b64 s[6:7], s[6:7], s[4:5]                           // 00000003BFDC: 88860406
	s_sub_u32 s22, s6, s4                                      // 00000003BFE0: 80960406
	s_load_dwordx8 s[4:11], s[0:1], 0x0                        // 00000003BFE4: C00E0100 00000000
	s_mov_b64 vcc, exec                                        // 00000003BFEC: BEEA017E
	s_cbranch_execnz 22                                        // 00000003BFF0: BF890016 <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_+0x44c>
	v_cvt_f32_u32_e32 v1, s26                                  // 00000003BFF4: 7E020C1A
	v_rcp_iflag_f32_e32 v1, v1                                 // 00000003BFF8: 7E024701
	s_nop 0                                                    // 00000003BFFC: BF800000
	v_mul_f32_e32 v1, 0x4f7ffffe, v1                           // 00000003C000: 0A0202FF 4F7FFFFE
	v_cvt_u32_f32_e32 v1, v1                                   // 00000003C008: 7E020F01
	s_sub_i32 s17, 0, s26                                      // 00000003C00C: 81911A80
	v_readfirstlane_b32 s14, v1                                // 00000003C010: 7E1C0501
	s_mul_i32 s17, s17, s14                                    // 00000003C014: 92110E11
	s_mul_hi_u32 s17, s14, s17                                 // 00000003C018: 9611110E
	s_add_i32 s14, s14, s17                                    // 00000003C01C: 810E110E
	s_mul_hi_u32 s14, s16, s14                                 // 00000003C020: 960E0E10
	s_add_i32 s20, s14, 1                                      // 00000003C024: 8114810E
	s_mul_i32 s17, s14, s26                                    // 00000003C028: 92111A0E
	s_sub_i32 s16, s16, s17                                    // 00000003C02C: 81901110
	s_sub_i32 s17, s16, s26                                    // 00000003C030: 81911A10
	s_cmp_ge_u32 s16, s26                                      // 00000003C034: BF091A10
	s_cselect_b32 s17, s17, s16                                // 00000003C038: 85111011
	s_cselect_b32 s14, s20, s14                                // 00000003C03C: 850E0E14
	s_add_i32 s16, s14, 1                                      // 00000003C040: 8110810E
	s_cmp_ge_u32 s17, s26                                      // 00000003C044: BF091A11
	s_cselect_b32 s22, s16, s14                                // 00000003C048: 85160E10
	s_load_dwordx2 s[16:17], s[0:1], 0x28                      // 00000003C04C: C0060400 00000028
	s_lshl_b32 s0, s29, 4                                      // 00000003C054: 8E00841D
	s_waitcnt lgkmcnt(0)                                       // 00000003C058: BF8CC07F
	s_add_u32 s20, s4, s29                                     // 00000003C05C: 80141D04
	s_addc_u32 s21, s5, s34                                    // 00000003C060: 82152205
	s_ashr_i32 s1, s0, 31                                      // 00000003C064: 90019F00
	s_add_u32 s0, s6, s0                                       // 00000003C068: 80000006
	s_addc_u32 s1, s7, s1                                      // 00000003C06C: 82010107
	s_ashr_i32 s29, s28, 31                                    // 00000003C070: 901D9F1C
	s_lshl_b64 s[4:5], s[28:29], 2                             // 00000003C074: 8E84821C
	s_add_u32 s8, s8, s4                                       // 00000003C078: 80080408
	s_addc_u32 s9, s9, s5                                      // 00000003C07C: 82090509
	s_add_u32 s4, s10, s4                                      // 00000003C080: 8004040A
	s_addc_u32 s5, s11, s5                                     // 00000003C084: 8205050B
	s_add_i32 s36, s3, -1                                      // 00000003C088: 8124C103
	s_ashr_i32 s29, s36, 31                                    // 00000003C08C: 901D9F24
	s_ashr_i32 s6, s3, 31                                      // 00000003C090: 90069F03
	s_lshr_b32 s6, s6, 26                                      // 00000003C094: 8F069A06
	s_add_i32 s6, s3, s6                                       // 00000003C098: 81060603
	s_lshl_b32 s6, s6, 4                                       // 00000003C09C: 8E068406
	s_and_b32 s10, s6, 0xfffffc00                              // 00000003C0A0: 860AFF06 FFFFFC00
	s_lshl_b32 s14, s31, 4                                     // 00000003C0A8: 8E0E841F
	s_sub_i32 s27, s2, s33                                     // 00000003C0AC: 819B2102
	s_add_i32 s2, s22, -1                                      // 00000003C0B0: 8102C116
	s_mul_hi_i32 s6, s2, s26                                   // 00000003C0B4: 96861A02
	s_mul_i32 s2, s2, s26                                      // 00000003C0B8: 92021A02
	s_add_i32 s10, s10, -1                                     // 00000003C0BC: 810AC10A
	s_ashr_i32 s7, s10, 31                                     // 00000003C0C0: 90079F0A
	s_add_u32 s2, s10, s2                                      // 00000003C0C4: 8002020A
	s_addc_u32 s6, s7, s6                                      // 00000003C0C8: 82060607
	s_add_u32 s2, s2, 1                                        // 00000003C0CC: 80028102
	s_addc_u32 s11, s6, 0                                      // 00000003C0D0: 820B8006
	s_cmp_gt_i32 s11, 0                                        // 00000003C0D4: BF02800B
	s_cselect_b64 s[6:7], -1, 0                                // 00000003C0D8: 858680C1
	s_and_b32 s10, s2, 0x80000000                              // 00000003C0DC: 860AFF02 80000000
	s_mov_b64 s[34:35], 0x80000000                             // 00000003C0E4: BEA201FF 80000000
	s_cmp_eq_u64 s[10:11], s[34:35]                            // 00000003C0EC: BF12220A
	s_cselect_b64 s[10:11], -1, 0                              // 00000003C0F0: 858A80C1
	s_or_b64 s[6:7], s[10:11], s[6:7]                          // 00000003C0F4: 8786060A
	s_and_b64 s[6:7], s[6:7], exec                             // 00000003C0F8: 86867E06
	s_cselect_b32 s2, 0x7fffffff, s2                           // 00000003C0FC: 850202FF 7FFFFFFF
	s_lshl_b32 s39, s27, 2                                     // 00000003C104: 8E27821B
	s_add_i32 s6, s13, 0x7f                                    // 00000003C108: 8106FF0D 0000007F
	s_ashr_i32 s7, s6, 31                                      // 00000003C110: 90079F06
	s_lshr_b32 s7, s7, 25                                      // 00000003C114: 8F079907
	s_add_i32 s6, s6, s7                                       // 00000003C118: 81060706
	s_ashr_i32 s23, s6, 7                                      // 00000003C11C: 90178706
	s_add_i32 s12, s12, -1                                     // 00000003C120: 810CC10C
	s_add_i32 s23, s23, -1                                     // 00000003C124: 8117C117
	s_mul_hi_i32 s6, s12, s25                                  // 00000003C128: 9686190C
	s_mul_i32 s7, s12, s25                                     // 00000003C12C: 9207190C
	s_add_u32 s7, s7, s36                                      // 00000003C130: 80072407
	s_addc_u32 s6, s6, s29                                     // 00000003C134: 82061D06
	s_add_u32 s22, s7, 1                                       // 00000003C138: 80168107
	s_addc_u32 s11, s6, 0                                      // 00000003C13C: 820B8006
	s_cmp_gt_i32 s11, 0                                        // 00000003C140: BF02800B
	s_cselect_b64 s[6:7], -1, 0                                // 00000003C144: 858680C1
	s_and_b32 s10, s22, 0x80000000                             // 00000003C148: 860AFF16 80000000
	s_cmp_eq_u64 s[10:11], s[34:35]                            // 00000003C150: BF12220A
	s_cselect_b64 s[10:11], -1, 0                              // 00000003C154: 858A80C1
	s_or_b64 s[6:7], s[10:11], s[6:7]                          // 00000003C158: 8786060A
	s_and_b64 s[6:7], s[6:7], exec                             // 00000003C15C: 86867E06
	s_cselect_b32 s22, 0x7fffffff, s22                         // 00000003C160: 851616FF 7FFFFFFF
	s_mul_hi_i32 s10, s23, s24                                 // 00000003C168: 968A1817
	s_mul_i32 s11, s23, s24                                    // 00000003C16C: 920B1817
	s_mul_hi_i32 s6, s12, s19                                  // 00000003C170: 9686130C
	s_mul_i32 s7, s12, s19                                     // 00000003C174: 9207130C
	s_not_b32 s29, s28                                         // 00000003C178: BE9D041C
	s_add_i32 s28, s29, s24                                    // 00000003C17C: 811C181D
	s_ashr_i32 s23, s28, 31                                    // 00000003C180: 90179F1C
	s_add_i32 s29, s29, s15                                    // 00000003C184: 811D0F1D
	s_ashr_i32 s15, s29, 31                                    // 00000003C188: 900F9F1D
	s_add_u32 s7, s7, s29                                      // 00000003C18C: 80071D07
	s_addc_u32 s6, s6, s15                                     // 00000003C190: 82060F06
	s_add_u32 s11, s11, s28                                    // 00000003C194: 800B1C0B
	s_addc_u32 s10, s10, s23                                   // 00000003C198: 820A170A
	s_add_u32 s31, s11, 1                                      // 00000003C19C: 801F810B
	s_addc_u32 s29, s10, 0                                     // 00000003C1A0: 821D800A
	s_add_u32 s38, s7, 1                                       // 00000003C1A4: 80268107
	s_addc_u32 s37, s6, 0                                      // 00000003C1A8: 82258006
	s_and_b32 s36, s38, 0x80000000                             // 00000003C1AC: 8624FF26 80000000
	s_cmp_eq_u64 s[36:37], s[34:35]                            // 00000003C1B4: BF122224
	s_cselect_b64 s[10:11], -1, 0                              // 00000003C1B8: 858A80C1
	s_cmp_gt_i32 s29, 0                                        // 00000003C1BC: BF02801D
	s_cselect_b64 s[6:7], -1, 0                                // 00000003C1C0: 858680C1
	s_cmp_gt_i32 s37, 0                                        // 00000003C1C4: BF028025
	s_cselect_b64 s[36:37], -1, 0                              // 00000003C1C8: 85A480C1
	s_or_b64 s[10:11], s[10:11], s[36:37]                      // 00000003C1CC: 878A240A
	s_and_b32 s28, s31, 0x80000000                             // 00000003C1D0: 861CFF1F 80000000
	s_cmp_eq_u64 s[28:29], s[34:35]                            // 00000003C1D8: BF12221C
	s_cselect_b64 s[28:29], -1, 0                              // 00000003C1DC: 859C80C1
	s_or_b64 s[6:7], s[28:29], s[6:7]                          // 00000003C1E0: 8786061C
	s_lshr_b32 s15, s27, 31                                    // 00000003C1E4: 8F0F9F1B
	s_add_i32 s15, s27, s15                                    // 00000003C1E8: 810F0F1B
	s_ashr_i32 s15, s15, 1                                     // 00000003C1EC: 900F810F
	s_add_i32 s28, s3, 0x1ff                                   // 00000003C1F0: 811CFF03 000001FF
	v_readfirstlane_b32 s3, v0                                 // 00000003C1F8: 7E060500
	v_mbcnt_lo_u32_b32 v1, -1, 0                               // 00000003C1FC: D28C0001 000100C1
	v_mbcnt_hi_u32_b32 v62, -1, v1                             // 00000003C204: D28D003E 000202C1
	v_lshlrev_b32_e32 v2, 4, v62                               // 00000003C20C: 24047C84
	v_and_b32_e32 v74, 0x1f0, v2                               // 00000003C210: 269404FF 000001F0
	s_lshr_b32 s23, s3, 5                                      // 00000003C218: 8F178503
	s_and_b32 s33, s23, 0x7fffffe                              // 00000003C21C: 8621FF17 07FFFFFE
	v_lshrrev_b32_e32 v58, 5, v62                              // 00000003C224: 20747C85
	v_add_u32_e32 v54, s33, v58                                // 00000003C228: 686C7421
	v_add_u32_e32 v1, s14, v54                                 // 00000003C22C: 68026C0E
	v_mul_lo_u32 v75, v1, s25                                  // 00000003C230: D285004B 00003301
	v_add_u32_e32 v50, v75, v74                                // 00000003C238: 6864954B
	s_lshr_b32 s23, s3, 4                                      // 00000003C23C: 8F178403
	s_and_b32 s34, s23, 0xffffff0                              // 00000003C240: 8622FF17 0FFFFFF0
	v_and_b32_e32 v1, 15, v62                                  // 00000003C248: 26027C8F
	v_or_b32_e32 v63, s34, v1                                  // 00000003C24C: 287E0222
	v_and_b32_e32 v59, 0x3f0, v2                               // 00000003C250: 267604FF 000003F0
	v_add_u32_e32 v2, s14, v63                                 // 00000003C258: 68047E0E
	s_getpc_b64 s[36:37]                                       // 00000003C25C: BEA41C00
	s_add_u32 s36, s36, 0xfffebc94                             // 00000003C260: 8024FF24 FFFEBC94
	s_addc_u32 s37, s37, -1                                    // 00000003C268: 8225FF25 FFFFFFFF
	s_mov_b32 s23, 0x20000                                     // 00000003C270: BE9700FF 00020000
	v_lshl_add_u32 v51, s25, 3, v50                            // 00000003C278: D1FD0033 04C90619
	buffer_load_dwordx4 v[46:49], v50, s[20:23], 0 offen       // 00000003C280: E05C1000 80052E32
	buffer_load_dwordx4 v[42:45], v51, s[20:23], 0 offen       // 00000003C288: E05C1000 80052A33
	s_bfe_u32 s3, s3, 0x20006                                  // 00000003C290: 9283FF03 00020006
	s_or_b32 s35, s3, s39                                      // 00000003C298: 87232703
	s_mul_i32 s35, s35, s26                                    // 00000003C29C: 92231A23
	v_or_b32_e32 v60, s35, v59                                 // 00000003C2A0: 28787623
	v_mul_lo_u32 v68, v2, s19                                  // 00000003C2A4: D2850044 00002702
	s_mul_i32 s15, s15, s24                                    // 00000003C2AC: 920F180F
	s_mov_b32 s3, s23                                          // 00000003C2B0: BE830017
	buffer_load_dwordx4 v[18:21], v60, s[0:3], 0 offen         // 00000003C2B4: E05C1000 8000123C
	buffer_load_dwordx4 v[38:41], v60, s[0:3], 0 offen offset:1024// 00000003C2BC: E05C1400 8000263C
	buffer_load_dwordx4 v[34:37], v60, s[0:3], 0 offen offset:2048// 00000003C2C4: E05C1800 8000223C
	buffer_load_dwordx4 v[30:33], v60, s[0:3], 0 offen offset:3072// 00000003C2CC: E05C1C00 80001E3C
	v_add_u32_e32 v6, 0x1000, v60                              // 00000003C2D4: 680C78FF 00001000
	buffer_load_dwordx4 v[26:29], v6, s[0:3], 0 offen          // 00000003C2DC: E05C1000 80001A06
	buffer_load_dwordx4 v[22:25], v6, s[0:3], 0 offen offset:1024// 00000003C2E4: E05C1400 80001606
	buffer_load_dwordx4 v[14:17], v6, s[0:3], 0 offen offset:2048// 00000003C2EC: E05C1800 80000E06
	buffer_load_dwordx4 v[2:5], v6, s[0:3], 0 offen offset:3072// 00000003C2F4: E05C1C00 80000206
	s_lshl_b32 s24, s38, 2                                     // 00000003C2FC: 8E188226
	s_and_b64 s[10:11], s[10:11], exec                         // 00000003C300: 868A7E0A
	s_cselect_b32 s10, -4, s24                                 // 00000003C304: 850A18C4
	s_mov_b32 s11, s23                                         // 00000003C308: BE8B0017
	v_lshlrev_b32_e32 v52, 2, v68                              // 00000003C30C: 24688882
	s_lshl_b32 s24, s15, 2                                     // 00000003C310: 8E18820F
	s_lshl_b32 s26, s31, 2                                     // 00000003C314: 8E1A821F
	s_and_b64 s[6:7], s[6:7], exec                             // 00000003C318: 86867E06
	s_cselect_b32 s6, -4, s26                                  // 00000003C31C: 85061AC4
	s_mov_b32 s7, s23                                          // 00000003C320: BE870017
	v_mov_b32_e32 v53, s24                                     // 00000003C324: 7E6A0218
	buffer_load_dwordx4 v[10:13], v53, s[4:7], 0 offen         // 00000003C328: E05C1000 80010A35
	buffer_load_dwordx4 v[6:9], v52, s[8:11], 0 offen          // 00000003C330: E05C1000 80020634
	s_load_dword s26, s[36:37], 0x0                            // 00000003C338: C0020692 00000000
	v_and_b32_e32 v53, 31, v62                                 // 00000003C340: 266A7C9F
	v_and_b32_e32 v67, 0x70, v62                               // 00000003C344: 26867CFF 00000070
	v_add_u32_e32 v66, 64, v67                                 // 00000003C34C: 688486C0
	v_or_b32_e32 v65, 0x80, v67                                // 00000003C350: 288286FF 00000080
	v_add_u32_e32 v64, 0xc0, v67                               // 00000003C358: 688086FF 000000C0
	v_or_b32_e32 v61, 0x100, v67                               // 00000003C360: 287A86FF 00000100
	v_add_u32_e32 v57, 0x140, v67                              // 00000003C368: 687286FF 00000140
	v_or_b32_e32 v56, 0x180, v67                               // 00000003C370: 287086FF 00000180
	v_add_u32_e32 v69, 0x1c0, v67                              // 00000003C378: 688A86FF 000001C0
	v_and_b32_e32 v52, 31, v54                                 // 00000003C380: 26686C9F
	v_lshlrev_b32_e32 v70, 9, v54                              // 00000003C384: 248C6C89
	v_lshlrev_b32_e32 v55, 9, v63                              // 00000003C388: 246E7E89
	v_lshlrev_b32_e32 v63, 4, v63                              // 00000003C38C: 247E7E84
	v_add_u32_e32 v54, 8, v54                                  // 00000003C390: 686C6C88
	v_xor_b32_e32 v52, v53, v52                                // 00000003C394: 2A686935
	v_and_b32_e32 v63, 0x1f0, v63                              // 00000003C398: 267E7EFF 000001F0
	v_and_b32_e32 v54, 31, v54                                 // 00000003C3A0: 266C6C9F
	v_lshl_or_b32 v72, v52, 4, v70                             // 00000003C3A4: D2000048 05190934
	v_xor_b32_e32 v67, v63, v67                                // 00000003C3AC: 2A86873F
	v_xor_b32_e32 v66, v63, v66                                // 00000003C3B0: 2A84853F
	v_xor_b32_e32 v65, v63, v65                                // 00000003C3B4: 2A82833F
	v_xor_b32_e32 v64, v63, v64                                // 00000003C3B8: 2A80813F
	v_xor_b32_e32 v61, v63, v61                                // 00000003C3BC: 2A7A7B3F
	v_xor_b32_e32 v57, v63, v57                                // 00000003C3C0: 2A72733F
	v_xor_b32_e32 v56, v63, v56                                // 00000003C3C4: 2A70713F
	v_xad_u32 v63, v63, v69, v55                               // 00000003C3C8: D1F3003F 04DE8B3F
	v_add_u32_e32 v71, 4, v68                                  // 00000003C3D0: 688E8884
	s_waitcnt lgkmcnt(0)                                       // 00000003C3D4: BF8CC07F
	s_add_i32 s15, s26, s15                                    // 00000003C3D8: 810F0F1A
	v_or_b32_e32 v70, v67, v55                                 // 00000003C3DC: 288C6F43
	v_or_b32_e32 v69, v66, v55                                 // 00000003C3E0: 288A6F42
	v_or_b32_e32 v68, v65, v55                                 // 00000003C3E4: 28886F41
	v_or_b32_e32 v67, v64, v55                                 // 00000003C3E8: 28866F40
	v_or_b32_e32 v66, v61, v55                                 // 00000003C3EC: 28846F3D
	v_or_b32_e32 v65, v57, v55                                 // 00000003C3F0: 28826F39
	v_or_b32_e32 v64, v56, v55                                 // 00000003C3F4: 28806F38
	s_waitcnt vmcnt(11)                                        // 00000003C3F8: BF8C0F7B
	ds_write_b128 v72, v[46:49]                                // 00000003C3FC: D9BE0000 00002E48
	v_xor_b32_e32 v46, v54, v53                                // 00000003C404: 2A5C6B36
	v_sub_u32_e32 v46, v46, v52                                // 00000003C408: 6A5C692E
	v_lshlrev_b32_e32 v46, 4, v46                              // 00000003C40C: 245C5C84
	v_add_u32_e32 v73, v72, v46                                // 00000003C410: 68925D48
	s_waitcnt vmcnt(10)                                        // 00000003C414: BF8C0F7A
	ds_write_b128 v73, v[42:45] offset:4096                    // 00000003C418: D9BE1000 00002A49
	v_add_u32_e32 v46, 0x200, v51                              // 00000003C420: 685C66FF 00000200
	buffer_load_dwordx4 v[42:45], v50, s[20:23], 0 offen offset:512// 00000003C428: E05C1200 80052A32
	buffer_load_dwordx4 v[54:57], v46, s[20:23], 0 offen       // 00000003C430: E05C1000 8005362E
	s_waitcnt lgkmcnt(0)                                       // 00000003C438: BF8CC07F
	s_barrier                                                  // 00000003C43C: BF8A0000
	ds_read_b128 v[50:53], v70                                 // 00000003C440: D9FE0000 32000046
	ds_read_b128 v[46:49], v69                                 // 00000003C448: D9FE0000 2E000045
	s_cmpk_lt_i32 s28, 0x600                                   // 00000003C450: B31C0600
	s_cbranch_scc1 383                                         // 00000003C454: BF85017F <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_+0xe54>
	s_lshr_b32 s28, s28, 9                                     // 00000003C458: 8F1C891C
	s_add_i32 s28, s28, -1                                     // 00000003C45C: 811CC11C
	s_lshr_b32 s28, s28, 1                                     // 00000003C460: 8F1C811C
	s_add_i32 s28, s28, 1                                      // 00000003C464: 811C811C
	s_lshl_b32 s29, s26, 3                                     // 00000003C468: 8E1D831A
	s_lshl_b32 s31, s26, 2                                     // 00000003C46C: 8E1F821A
	s_add_i32 s34, s14, s34                                    // 00000003C470: 8122220E
	v_add_u32_e32 v60, s34, v1                                 // 00000003C474: 68780222
	v_mul_lo_u32 v60, s19, v60                                 // 00000003C478: D285003C 00027813
	v_lshl_add_u32 v76, v60, 2, 44                             // 00000003C480: D1FD004C 02B1053C
	v_add_u32_e32 v59, s35, v59                                // 00000003C488: 68767623
	v_add_u32_e32 v79, 0x5c00, v59                             // 00000003C48C: 689E76FF 00005C00
	s_add_i32 s33, s33, s14                                    // 00000003C494: 81210E21
	v_add3_u32 v58, s33, v58, 8                                // 00000003C498: D1FF003A 02227421
	v_mul_lo_u32 v77, s25, v58                                 // 00000003C4A0: D285004D 00027419
	v_mov_b32_e32 v58, 0                                       // 00000003C4A8: 7E740280
	v_mov_b32_e32 v59, v58                                     // 00000003C4AC: 7E76033A
	v_mov_b32_e32 v60, v58                                     // 00000003C4B0: 7E78033A
	v_mov_b32_e32 v61, v58                                     // 00000003C4B4: 7E7A033A
	s_waitcnt vmcnt(2)                                         // 00000003C4B8: BF8C0F72
	v_mov_b32_e32 v98, v9                                      // 00000003C4BC: 7EC40309
	v_mov_b32_e32 v126, v8                                     // 00000003C4C0: 7EFC0308
	v_mov_b32_e32 v132, v7                                     // 00000003C4C4: 7F080307
	v_mov_b32_e32 v120, v6                                     // 00000003C4C8: 7EF00306
	v_mov_b32_e32 v128, v13                                    // 00000003C4CC: 7F00030D
	v_mov_b32_e32 v130, v12                                    // 00000003C4D0: 7F04030C
	v_mov_b32_e32 v134, v11                                    // 00000003C4D4: 7F0C030B
	v_mov_b32_e32 v84, v10                                     // 00000003C4D8: 7EA8030A
	v_mov_b32_e32 v78, v79                                     // 00000003C4DC: 7E9C034F
	v_add_u32_e32 v90, 0xffffc400, v78                         // 00000003C4E0: 68B49CFF FFFFC400
	v_add_u32_e32 v122, v74, v75                               // 00000003C4E8: 68F4974A
	s_waitcnt vmcnt(1)                                         // 00000003C4EC: BF8C0F71
	ds_write_b128 v72, v[42:45] offset:8192                    // 00000003C4F0: D9BE2000 00002A48
	s_waitcnt vmcnt(0)                                         // 00000003C4F8: BF8C0F70
	ds_write_b128 v73, v[54:57] offset:12288                   // 00000003C4FC: D9BE3000 00003649
	buffer_load_dwordx4 v[116:119], v122, s[20:23], 0 offen offset:1024// 00000003C504: E05C1400 8005747A
	s_waitcnt lgkmcnt(3)                                       // 00000003C50C: BF8CC37F
	v_mfma_f32_16x16x32_fp8_fp8 v[6:9], v[18:19], v[50:51], 0  // 00000003C510: D3F30006 02026512
	s_add_i32 s19, s31, s24                                    // 00000003C518: 8113181F
	ds_read_b128 v[54:57], v68                                 // 00000003C51C: D9FE0000 36000044
	v_add_u32_e32 v129, v74, v77                               // 00000003C524: 69029B4A
	v_add_u32_e32 v89, 0xffffc800, v78                         // 00000003C528: 68B29CFF FFFFC800
	buffer_load_dwordx4 v[112:115], v129, s[20:23], 0 offen offset:1024// 00000003C530: E05C1400 80057081
	s_waitcnt lgkmcnt(0)                                       // 00000003C538: BF8CC07F
	s_barrier                                                  // 00000003C53C: BF8A0000
	v_mfma_f32_16x16x32_fp8_fp8 v[6:9], v[20:21], v[52:53], v[6:9]// 00000003C540: D3F30006 041A6914
	ds_read_b128 v[50:53], v67                                 // 00000003C548: D9FE0000 32000043
	s_waitcnt lgkmcnt(0)                                       // 00000003C550: BF8CC07F
	s_barrier                                                  // 00000003C554: BF8A0000
	v_add_u32_e32 v83, 0xffffcc00, v78                         // 00000003C558: 68A69CFF FFFFCC00
	v_add_u32_e32 v82, 0xffffd000, v78                         // 00000003C560: 68A49CFF FFFFD000
	v_mfma_f32_16x16x32_fp8_fp8 v[10:13], v[38:39], v[46:47], v[6:9]// 00000003C568: D3F3000A 041A5D26
	s_nop 2                                                    // 00000003C570: BF800002
	ds_read_b128 v[6:9], v66                                   // 00000003C574: D9FE0000 06000042
	s_waitcnt lgkmcnt(0)                                       // 00000003C57C: BF8CC07F
	s_barrier                                                  // 00000003C580: BF8A0000
	v_add_u32_e32 v81, 0xffffd400, v78                         // 00000003C584: 68A29CFF FFFFD400
	v_add_u32_e32 v80, 0xffffd800, v78                         // 00000003C58C: 68A09CFF FFFFD800
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[40:41], v[48:49], v[10:13]// 00000003C594: D3F30026 042A6128
	s_nop 2                                                    // 00000003C59C: BF800002
	ds_read_b128 v[10:13], v65                                 // 00000003C5A0: D9FE0000 0A000041
	v_add_u32_e32 v86, 0xffffdc00, v78                         // 00000003C5A8: 68AC9CFF FFFFDC00
	v_add_u32_e32 v88, 0xffffe000, v78                         // 00000003C5B0: 68B09CFF FFFFE000
	v_mfma_f32_16x16x32_fp8_fp8 v[18:21], v[34:35], v[54:55], 0// 00000003C5B8: D3F30012 02026D22
	s_waitcnt lgkmcnt(0)                                       // 00000003C5C0: BF8CC07F
	s_barrier                                                  // 00000003C5C4: BF8A0000
	ds_read_b128 v[42:45], v64                                 // 00000003C5C8: D9FE0000 2A000040
	s_waitcnt lgkmcnt(0)                                       // 00000003C5D0: BF8CC07F
	s_barrier                                                  // 00000003C5D4: BF8A0000
	v_add_u32_e32 v108, 0xffffe400, v78                        // 00000003C5D8: 68D89CFF FFFFE400
	v_subrev_u32_e32 v87, 28, v76                              // 00000003C5E0: 6CAE989C
	v_mfma_f32_16x16x32_fp8_fp8 v[34:37], v[36:37], v[56:57], v[18:21]// 00000003C5E4: D3F30022 044A7124
	s_nop 2                                                    // 00000003C5EC: BF800002
	ds_read_b128 v[18:21], v63                                 // 00000003C5F0: D9FE0000 1200003F
	s_waitcnt lgkmcnt(0)                                       // 00000003C5F8: BF8CC07F
	s_barrier                                                  // 00000003C5FC: BF8A0000
	s_waitcnt lgkmcnt(0)                                       // 00000003C600: BF8CC07F
	s_barrier                                                  // 00000003C604: BF8A0000
	s_waitcnt lgkmcnt(0)                                       // 00000003C608: BF8CC07F
	s_barrier                                                  // 00000003C60C: BF8A0000
	v_subrev_u32_e32 v125, 24, v76                             // 00000003C610: 6CFA9898
	v_subrev_u32_e32 v127, 20, v76                             // 00000003C614: 6CFE9894
	v_mfma_f32_16x16x32_fp8_fp8 v[46:49], v[30:31], v[50:51], v[34:37]// 00000003C618: D3F3002E 048A651E
	s_nop 2                                                    // 00000003C620: BF800002
	ds_read_b128 v[34:37], v70 offset:8192                     // 00000003C624: D9FE2000 22000046
	v_add_u32_e32 v121, -16, v76                               // 00000003C62C: 68F298D0
	v_add_u32_e32 v123, 0xffffe800, v78                        // 00000003C630: 68F69CFF FFFFE800
	v_mfma_f32_16x16x32_fp8_fp8 v[30:33], v[32:33], v[52:53], v[46:49]// 00000003C638: D3F3001E 04BA6920
	v_add_u32_e32 v99, 0xfffff400, v78                         // 00000003C640: 68C69CFF FFFFF400
	v_add_u32_e32 v85, 0xfffff800, v78                         // 00000003C648: 68AA9CFF FFFFF800
	v_add_u32_e32 v79, 0xfffffc00, v78                         // 00000003C650: 689E9CFF FFFFFC00
	v_mfma_f32_16x16x32_fp8_fp8 v[46:49], v[26:27], v[6:7], 0  // 00000003C658: D3F3002E 02020D1A
	v_add_u32_e32 v109, -12, v76                               // 00000003C660: 68DA98CC
	v_add_u32_e32 v56, -8, v76                                 // 00000003C664: 687098C8
	v_add_u32_e32 v55, -4, v76                                 // 00000003C668: 686E98C4
	v_mfma_f32_16x16x32_fp8_fp8 v[6:9], v[28:29], v[8:9], v[46:49]// 00000003C66C: D3F30006 04BA111C
	s_add_i32 s24, s29, s24                                    // 00000003C674: 8118181D
	v_mov_b32_e32 v57, s19                                     // 00000003C678: 7E720213
	v_mov_b32_e32 v54, s24                                     // 00000003C67C: 7E6C0218
	v_mfma_f32_16x16x32_fp8_fp8 v[26:29], v[22:23], v[10:11], v[6:9]// 00000003C680: D3F3001A 041A1516
	s_nop 2                                                    // 00000003C688: BF800002
	buffer_load_dwordx4 v[8:11], v90, s[0:3], 0 offen          // 00000003C68C: E05C1000 8000085A
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[24:25], v[12:13], v[26:29]// 00000003C694: D3F30016 046A1918
	buffer_load_dwordx4 v[104:107], v89, s[0:3], 0 offen       // 00000003C69C: E05C1000 80006859
	v_mfma_f32_16x16x32_fp8_fp8 v[12:15], v[14:15], v[42:43], 0// 00000003C6A4: D3F3000C 0202550E
	buffer_load_dwordx4 v[50:53], v83, s[0:3], 0 offen         // 00000003C6AC: E05C1000 80003253
	v_mfma_f32_16x16x32_fp8_fp8 v[12:15], v[16:17], v[44:45], v[12:15]// 00000003C6B4: D3F3000C 04325910
	buffer_load_dwordx4 v[94:97], v82, s[0:3], 0 offen         // 00000003C6BC: E05C1000 80005E52
	buffer_load_dwordx4 v[46:49], v81, s[0:3], 0 offen         // 00000003C6C4: E05C1000 80002E51
	buffer_load_dwordx4 v[90:93], v80, s[0:3], 0 offen         // 00000003C6CC: E05C1000 80005A50
	v_mfma_f32_16x16x32_fp8_fp8 v[12:15], v[2:3], v[18:19], v[12:15]// 00000003C6D4: D3F3000C 04322502
	buffer_load_dwordx4 v[100:103], v86, s[0:3], 0 offen       // 00000003C6DC: E05C1000 80006456
	buffer_load_dwordx4 v[80:83], v88, s[0:3], 0 offen         // 00000003C6E4: E05C1000 80005058
	buffer_load_dword v124, v87, s[8:11], 0 offen              // 00000003C6EC: E0501000 80027C57
	v_mfma_f32_16x16x32_fp8_fp8 v[2:5], v[4:5], v[20:21], v[12:15]// 00000003C6F4: D3F30002 04322904
	buffer_load_dwordx4 v[86:89], v57, s[4:7], 0 offen         // 00000003C6FC: E05C1000 80015639
	buffer_load_dword v6, v109, s[8:11], 0 offen               // 00000003C704: E0501000 8002066D
	buffer_load_dword v7, v56, s[8:11], 0 offen                // 00000003C70C: E0501000 80020738
	s_waitcnt vmcnt(11) lgkmcnt(0)                             // 00000003C714: BF8C007B
	v_mfma_f32_16x16x32_fp8_fp8 v[12:15], v[8:9], v[34:35], 0  // 00000003C718: D3F3000C 02024508
	buffer_load_dwordx4 v[18:21], v108, s[0:3], 0 offen        // 00000003C720: E05C1000 8000126C
	buffer_load_dword v8, v55, s[8:11], 0 offen                // 00000003C728: E0501000 80020837
	buffer_load_dword v9, v76, s[8:11], 0 offen                // 00000003C730: E0501000 8002094C
	v_mfma_f32_16x16x32_fp8_fp8 v[108:111], v[10:11], v[36:37], v[12:15]// 00000003C738: D3F3006C 0432490A
	s_nop 2                                                    // 00000003C740: BF800002
	buffer_load_dwordx4 v[10:13], v54, s[4:7], 0 offen         // 00000003C744: E05C1000 80010A36
	buffer_load_dwordx4 v[42:45], v122, s[20:23], 0 offen offset:1536// 00000003C74C: E05C1600 80052A7A
	v_pk_mul_f32 v[16:17], v[84:85], v[38:39] op_sel_hi:[0,1]  // 00000003C754: D3B14010 10024D54
	v_pk_mul_f32 v[14:15], v[84:85], v[40:41] op_sel_hi:[0,1]  // 00000003C75C: D3B1400E 10025154
	buffer_load_dwordx4 v[54:57], v129, s[20:23], 0 offen offset:1536// 00000003C764: E05C1600 80053681
	buffer_load_dword v84, v125, s[8:11], 0 offen              // 00000003C76C: E0501000 8002547D
	buffer_load_dword v122, v127, s[8:11], 0 offen             // 00000003C774: E0501000 80027A7F
	v_pk_fma_f32 v[28:29], v[120:121], v[16:17], v[60:61] op_sel_hi:[0,1,1]// 00000003C77C: D3B0401C 14F22178
	v_pk_fma_f32 v[16:17], v[120:121], v[14:15], v[58:59] op_sel_hi:[0,1,1]// 00000003C784: D3B04010 14EA1D78
	buffer_load_dword v120, v121, s[8:11], 0 offen             // 00000003C78C: E0501000 80027879
	buffer_load_dwordx4 v[38:41], v123, s[0:3], 0 offen        // 00000003C794: E05C1000 8000267B
	v_pk_mul_f32 v[26:27], v[134:135], v[30:31] op_sel_hi:[0,1]// 00000003C79C: D3B1401A 10023D86
	v_pk_mul_f32 v[14:15], v[134:135], v[32:33] op_sel_hi:[0,1]// 00000003C7A4: D3B1400E 10024186
	ds_read_b128 v[58:61], v69 offset:8192                     // 00000003C7AC: D9FE2000 3A000045
	v_pk_fma_f32 v[28:29], v[132:133], v[26:27], v[28:29] op_sel_hi:[0,1,1]// 00000003C7B4: D3B0401C 14723584
	v_add_u32_e32 v123, 0xffffec00, v78                        // 00000003C7BC: 68F69CFF FFFFEC00
	v_add_u32_e32 v121, 0xfffff000, v78                        // 00000003C7C4: 68F29CFF FFFFF000
	v_pk_fma_f32 v[26:27], v[132:133], v[14:15], v[16:17] op_sel_hi:[0,1,1]// 00000003C7CC: D3B0401A 14421D84
	v_pk_mul_f32 v[16:17], v[130:131], v[22:23] op_sel_hi:[0,1]// 00000003C7D4: D3B14010 10022D82
	v_pk_mul_f32 v[14:15], v[130:131], v[24:25] op_sel_hi:[0,1]// 00000003C7DC: D3B1400E 10023182
	buffer_load_dwordx4 v[34:37], v123, s[0:3], 0 offen        // 00000003C7E4: E05C1000 8000227B
	buffer_load_dwordx4 v[30:33], v121, s[0:3], 0 offen        // 00000003C7EC: E05C1000 80001E79
	v_pk_fma_f32 v[16:17], v[126:127], v[16:17], v[28:29] op_sel_hi:[0,1,1]// 00000003C7F4: D3B04010 1472217E
	v_pk_fma_f32 v[126:127], v[126:127], v[14:15], v[26:27] op_sel_hi:[0,1,1]// 00000003C7FC: D3B0407E 146A1D7E
	buffer_load_dwordx4 v[26:29], v99, s[0:3], 0 offen         // 00000003C804: E05C1000 80001A63
	v_pk_mul_f32 v[14:15], v[128:129], v[2:3] op_sel_hi:[0,1]  // 00000003C80C: D3B1400E 10020580
	v_pk_mul_f32 v[2:3], v[128:129], v[4:5] op_sel_hi:[0,1]    // 00000003C814: D3B14002 10020980
	buffer_load_dwordx4 v[22:25], v85, s[0:3], 0 offen         // 00000003C81C: E05C1000 80001655
	v_pk_fma_f32 v[128:129], v[98:99], v[14:15], v[16:17] op_sel_hi:[0,1,1]// 00000003C824: D3B04080 14421D62
	buffer_load_dwordx4 v[14:17], v79, s[0:3], 0 offen         // 00000003C82C: E05C1000 80000E4F
	v_pk_fma_f32 v[126:127], v[98:99], v[2:3], v[126:127] op_sel_hi:[0,1,1]// 00000003C834: D3B0407E 15FA0562
	buffer_load_dwordx4 v[2:5], v78, s[0:3], 0 offen           // 00000003C83C: E05C1000 8000024E
	s_add_i32 s15, s15, s26                                    // 00000003C844: 810F1A0F
	v_add_u32_e32 v71, 8, v71                                  // 00000003C848: 688E8E88
	s_waitcnt vmcnt(26) lgkmcnt(0)                             // 00000003C84C: BF8C407A
	v_mfma_f32_16x16x32_fp8_fp8 v[108:111], v[104:105], v[58:59], v[108:111]// 00000003C850: D3F3006C 05B27568
	s_add_i32 s15, s15, s26                                    // 00000003C858: 810F1A0F
	ds_write_b128 v72, v[116:119]                              // 00000003C85C: D9BE0000 00007448
	ds_write_b128 v73, v[112:115] offset:4096                  // 00000003C864: D9BE1000 00007049
	v_mfma_f32_16x16x32_fp8_fp8 v[108:111], v[106:107], v[60:61], v[108:111]// 00000003C86C: D3F3006C 05B2796A
	ds_read_b128 v[104:107], v68 offset:8192                   // 00000003C874: D9FE2000 68000044
	s_waitcnt lgkmcnt(0)                                       // 00000003C87C: BF8CC07F
	s_barrier                                                  // 00000003C880: BF8A0000
	s_waitcnt vmcnt(25)                                        // 00000003C884: BF8C4F79
	v_mfma_f32_16x16x32_fp8_fp8 v[112:115], v[50:51], v[104:105], 0// 00000003C888: D3F30070 0202D132
	ds_read_b128 v[58:61], v67 offset:8192                     // 00000003C890: D9FE2000 3A000043
	s_waitcnt lgkmcnt(0)                                       // 00000003C898: BF8CC07F
	s_barrier                                                  // 00000003C89C: BF8A0000
	v_mfma_f32_16x16x32_fp8_fp8 v[104:107], v[52:53], v[106:107], v[112:115]// 00000003C8A0: D3F30068 05C2D534
	ds_read_b128 v[50:53], v66 offset:8192                     // 00000003C8A8: D9FE2000 32000042
	s_waitcnt lgkmcnt(0)                                       // 00000003C8B0: BF8CC07F
	s_barrier                                                  // 00000003C8B4: BF8A0000
	s_waitcnt vmcnt(24)                                        // 00000003C8B8: BF8C4F78
	v_mfma_f32_16x16x32_fp8_fp8 v[104:107], v[94:95], v[58:59], v[104:107]// 00000003C8BC: D3F30068 05A2755E
	ds_read_b128 v[112:115], v65 offset:8192                   // 00000003C8C4: D9FE2000 70000041
	s_waitcnt lgkmcnt(0)                                       // 00000003C8CC: BF8CC07F
	s_barrier                                                  // 00000003C8D0: BF8A0000
	v_mfma_f32_16x16x32_fp8_fp8 v[96:99], v[96:97], v[60:61], v[104:107]// 00000003C8D4: D3F30060 05A27960
	s_nop 2                                                    // 00000003C8DC: BF800002
	ds_read_b128 v[104:107], v64 offset:8192                   // 00000003C8E0: D9FE2000 68000040
	s_waitcnt lgkmcnt(0)                                       // 00000003C8E8: BF8CC07F
	s_barrier                                                  // 00000003C8EC: BF8A0000
	s_waitcnt vmcnt(23)                                        // 00000003C8F0: BF8C4F77
	v_mfma_f32_16x16x32_fp8_fp8 v[116:119], v[46:47], v[50:51], 0// 00000003C8F4: D3F30074 0202652E
	ds_read_b128 v[58:61], v63 offset:8192                     // 00000003C8FC: D9FE2000 3A00003F
	s_waitcnt lgkmcnt(0)                                       // 00000003C904: BF8CC07F
	s_barrier                                                  // 00000003C908: BF8A0000
	v_mfma_f32_16x16x32_fp8_fp8 v[46:49], v[48:49], v[52:53], v[116:119]// 00000003C90C: D3F3002E 05D26930
	s_waitcnt lgkmcnt(0)                                       // 00000003C914: BF8CC07F
	s_barrier                                                  // 00000003C918: BF8A0000
	s_waitcnt vmcnt(22) lgkmcnt(0)                             // 00000003C91C: BF8C4076
	v_mfma_f32_16x16x32_fp8_fp8 v[116:119], v[90:91], v[112:113], v[46:49]// 00000003C920: D3F30074 04BAE15A
	s_barrier                                                  // 00000003C928: BF8A0000
	ds_read_b128 v[50:53], v70                                 // 00000003C92C: D9FE0000 32000046
	s_nop 0                                                    // 00000003C934: BF800000
	ds_read_b128 v[46:49], v69                                 // 00000003C938: D9FE0000 2E000045
	v_mfma_f32_16x16x32_fp8_fp8 v[90:93], v[92:93], v[114:115], v[116:119]// 00000003C940: D3F3005A 05D2E55C
	s_waitcnt vmcnt(18)                                        // 00000003C948: BF8C4F72
	v_mov_b32_e32 v112, v89                                    // 00000003C94C: 7EE00359
	v_pk_mul_f32 v[114:115], v[86:87], v[108:109] op_sel_hi:[0,1]// 00000003C950: D3B14072 1002D956
	v_pk_mul_f32 v[94:95], v[86:87], v[110:111] op_sel_hi:[0,1]// 00000003C958: D3B1405E 1002DD56
	v_mfma_f32_16x16x32_fp8_fp8 v[108:111], v[100:101], v[104:105], 0// 00000003C960: D3F3006C 0202D164
	v_fma_f32 v100, v124, v114, v128                           // 00000003C968: D1CB0064 0602E57C
	v_fma_f32 v101, v124, v115, v129                           // 00000003C970: D1CB0065 0606E77C
	v_pk_fma_f32 v[104:105], v[124:125], v[94:95], v[126:127] op_sel_hi:[0,1,1]// 00000003C978: D3B04068 15FABD7C
	v_pk_mul_f32 v[114:115], v[86:87], v[96:97] op_sel:[1,0]   // 00000003C980: D3B14872 1802C156
	v_mfma_f32_16x16x32_fp8_fp8 v[94:97], v[102:103], v[106:107], v[108:111]// 00000003C988: D3F3005E 05B2D566
	v_mul_f32_e64 v86, v87, v98                                // 00000003C990: D1050056 0002C557
	v_mul_f32_e64 v87, v87, v99                                // 00000003C998: D1050057 0002C757
	s_waitcnt vmcnt(9)                                         // 00000003C9A0: BF8C0F79
	v_pk_fma_f32 v[100:101], v[84:85], v[114:115], v[100:101] op_sel_hi:[0,1,1]// 00000003C9A4: D3B04064 1592E554
	v_pk_fma_f32 v[98:99], v[84:85], v[86:87], v[104:105] op_sel_hi:[0,1,1]// 00000003C9AC: D3B04062 15A2AD54
	v_mfma_f32_16x16x32_fp8_fp8 v[84:87], v[80:81], v[58:59], v[94:97]// 00000003C9B4: D3F30054 057A7550
	v_mul_f32_e64 v58, v88, v90                                // 00000003C9BC: D105003A 0002B558
	v_mul_f32_e64 v59, v88, v91                                // 00000003C9C4: D105003B 0002B758
	v_pk_mul_f32 v[80:81], v[88:89], v[92:93] op_sel_hi:[0,1]  // 00000003C9CC: D3B14050 1002B958
	s_waitcnt vmcnt(8)                                         // 00000003C9D4: BF8C0F78
	v_pk_fma_f32 v[88:89], v[122:123], v[58:59], v[100:101] op_sel_hi:[0,1,1]// 00000003C9D8: D3B04058 1592757A
	v_mfma_f32_16x16x32_fp8_fp8 v[58:61], v[82:83], v[60:61], v[84:87]// 00000003C9E0: D3F3003A 05527952
	v_fma_f32 v80, v122, v80, v98                              // 00000003C9E8: D1CB0050 058AA17A
	v_fma_f32 v81, v122, v81, v99                              // 00000003C9F0: D1CB0051 058EA37A
	s_nop 4                                                    // 00000003C9F8: BF800004
	v_pk_mul_f32 v[82:83], v[112:113], v[58:59] op_sel_hi:[0,1]// 00000003C9FC: D3B14052 10027570
	v_pk_mul_f32 v[58:59], v[112:113], v[60:61] op_sel_hi:[0,1]// 00000003CA04: D3B1403A 10027970
	s_waitcnt vmcnt(7)                                         // 00000003CA0C: BF8C0F77
	v_pk_fma_f32 v[60:61], v[120:121], v[82:83], v[88:89] op_sel_hi:[0,1,1]// 00000003CA10: D3B0403C 1562A578
	v_pk_fma_f32 v[58:59], v[120:121], v[58:59], v[80:81] op_sel_hi:[0,1,1]// 00000003CA18: D3B0403A 15427578
	s_add_i32 s28, s28, -1                                     // 00000003CA20: 811CC11C
	v_add_u32_e32 v76, 32, v76                                 // 00000003CA24: 689898A0
	v_add_u32_e32 v79, 0x4000, v78                             // 00000003CA28: 689E9CFF 00004000
	v_add_u32_e32 v77, 0x400, v77                              // 00000003CA30: 689A9AFF 00000400
	s_cmp_gt_u32 s28, 1                                        // 00000003CA38: BF08811C
	v_add_u32_e32 v75, 0x400, v75                              // 00000003CA3C: 689696FF 00000400
	s_cbranch_scc1 65180                                       // 00000003CA44: BF85FE9C <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_+0x8b8>
	v_add_u32_e32 v74, 0x400, v78                              // 00000003CA48: 68949CFF 00000400
	s_branch 6                                                 // 00000003CA50: BF820006 <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_+0xe6c>
	v_add_u32_e32 v74, 0x2000, v60                             // 00000003CA54: 689478FF 00002000
	v_mov_b32_e32 v61, 0                                       // 00000003CA5C: 7E7A0280
	v_mov_b32_e32 v60, v61                                     // 00000003CA60: 7E78033D
	v_mov_b32_e32 v59, v61                                     // 00000003CA64: 7E76033D
	v_mov_b32_e32 v58, v61                                     // 00000003CA68: 7E74033D
	buffer_load_dwordx4 v[100:103], v74, s[0:3], 0 offen       // 00000003CA6C: E05C1000 8000644A
	buffer_load_dwordx4 v[96:99], v74, s[0:3], 0 offen offset:1024// 00000003CA74: E05C1400 8000604A
	buffer_load_dwordx4 v[92:95], v74, s[0:3], 0 offen offset:2048// 00000003CA7C: E05C1800 80005C4A
	buffer_load_dwordx4 v[88:91], v74, s[0:3], 0 offen offset:3072// 00000003CA84: E05C1C00 8000584A
	s_waitcnt vmcnt(5)                                         // 00000003CA8C: BF8C0F75
	ds_write_b128 v72, v[42:45] offset:8192                    // 00000003CA90: D9BE2000 00002A48
	s_waitcnt vmcnt(4)                                         // 00000003CA98: BF8C0F74
	ds_write_b128 v73, v[54:57] offset:12288                   // 00000003CA9C: D9BE3000 00003649
	s_waitcnt lgkmcnt(3)                                       // 00000003CAA4: BF8CC37F
	v_mfma_f32_16x16x32_fp8_fp8 v[104:107], v[18:19], v[50:51], 0// 00000003CAA8: D3F30068 02026512
	ds_read_b128 v[112:115], v68                               // 00000003CAB0: D9FE0000 70000044
	v_add_u32_e32 v18, 0x1000, v74                             // 00000003CAB8: 682494FF 00001000
	buffer_load_dwordx4 v[84:87], v18, s[0:3], 0 offen         // 00000003CAC0: E05C1000 80005412
	buffer_load_dwordx4 v[80:83], v18, s[0:3], 0 offen offset:1024// 00000003CAC8: E05C1400 80005012
	buffer_load_dwordx4 v[76:79], v18, s[0:3], 0 offen offset:2048// 00000003CAD0: E05C1800 80004C12
	buffer_load_dwordx4 v[72:75], v18, s[0:3], 0 offen offset:3072// 00000003CAD8: E05C1C00 80004812
	v_lshlrev_b32_e32 v18, 2, v71                              // 00000003CAE0: 24248E82
	buffer_load_dwordx4 v[42:45], v18, s[8:11], 0 offen        // 00000003CAE4: E05C1000 80022A12
	s_lshl_b32 s0, s15, 2                                      // 00000003CAEC: 8E00820F
	v_mov_b32_e32 v18, s0                                      // 00000003CAF0: 7E240200
	buffer_load_dwordx4 v[54:57], v18, s[4:7], 0 offen         // 00000003CAF4: E05C1000 80013612
	v_mfma_f32_16x16x32_fp8_fp8 v[18:21], v[20:21], v[52:53], v[104:107]// 00000003CAFC: D3F30012 05A26914
	s_waitcnt lgkmcnt(0)                                       // 00000003CB04: BF8CC07F
	s_barrier                                                  // 00000003CB08: BF8A0000
	ds_read_b128 v[108:111], v67                               // 00000003CB0C: D9FE0000 6C000043
	v_mfma_f32_16x16x32_fp8_fp8 v[18:21], v[38:39], v[46:47], v[18:21]// 00000003CB14: D3F30012 044A5D26
	s_waitcnt lgkmcnt(0)                                       // 00000003CB1C: BF8CC07F
	s_barrier                                                  // 00000003CB20: BF8A0000
	ds_read_b128 v[104:107], v66                               // 00000003CB24: D9FE0000 68000042
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[40:41], v[48:49], v[18:21]// 00000003CB2C: D3F30026 044A6128
	s_waitcnt lgkmcnt(0)                                       // 00000003CB34: BF8CC07F
	s_barrier                                                  // 00000003CB38: BF8A0000
	ds_read_b128 v[50:53], v65                                 // 00000003CB3C: D9FE0000 32000041
	v_mfma_f32_16x16x32_fp8_fp8 v[18:21], v[34:35], v[112:113], 0// 00000003CB44: D3F30012 0202E122
	s_waitcnt lgkmcnt(0)                                       // 00000003CB4C: BF8CC07F
	s_barrier                                                  // 00000003CB50: BF8A0000
	ds_read_b128 v[46:49], v64                                 // 00000003CB54: D9FE0000 2E000040
	v_mfma_f32_16x16x32_fp8_fp8 v[34:37], v[36:37], v[114:115], v[18:21]// 00000003CB5C: D3F30022 044AE524
	s_waitcnt lgkmcnt(0)                                       // 00000003CB64: BF8CC07F
	s_barrier                                                  // 00000003CB68: BF8A0000
	s_nop 0                                                    // 00000003CB6C: BF800000
	ds_read_b128 v[18:21], v63                                 // 00000003CB70: D9FE0000 1200003F
	v_mfma_f32_16x16x32_fp8_fp8 v[34:37], v[30:31], v[108:109], v[34:37]// 00000003CB78: D3F30022 048AD91E
	v_mfma_f32_16x16x32_fp8_fp8 v[30:33], v[32:33], v[110:111], v[34:37]// 00000003CB80: D3F3001E 048ADD20
	v_mfma_f32_16x16x32_fp8_fp8 v[34:37], v[26:27], v[104:105], 0// 00000003CB88: D3F30022 0202D11A
	v_mfma_f32_16x16x32_fp8_fp8 v[26:29], v[28:29], v[106:107], v[34:37]// 00000003CB90: D3F3001A 048AD51C
	v_mfma_f32_16x16x32_fp8_fp8 v[26:29], v[22:23], v[50:51], v[26:29]// 00000003CB98: D3F3001A 046A6516
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[24:25], v[52:53], v[26:29]// 00000003CBA0: D3F30016 046A6918
	v_mfma_f32_16x16x32_fp8_fp8 v[26:29], v[14:15], v[46:47], 0// 00000003CBA8: D3F3001A 02025D0E
	v_mfma_f32_16x16x32_fp8_fp8 v[14:17], v[16:17], v[48:49], v[26:29]// 00000003CBB0: D3F3000E 046A6110
	s_waitcnt lgkmcnt(0)                                       // 00000003CBB8: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[14:17], v[2:3], v[18:19], v[14:17]// 00000003CBBC: D3F3000E 043A2502
	v_mov_b32_e32 v2, v38                                      // 00000003CBC4: 7E040326
	v_mov_b32_e32 v3, v40                                      // 00000003CBC8: 7E060328
	v_mov_b32_e32 v34, v13                                     // 00000003CBCC: 7E44030D
	v_mfma_f32_16x16x32_fp8_fp8 v[18:21], v[4:5], v[20:21], v[14:17]// 00000003CBD0: D3F30012 043A2904
	s_nop 6                                                    // 00000003CBD8: BF800006
	v_mov_b32_e32 v4, v18                                      // 00000003CBDC: 7E080312
	v_mov_b32_e32 v5, v20                                      // 00000003CBE0: 7E0A0314
	v_pk_mul_f32 v[16:17], v[34:35], v[4:5] op_sel_hi:[0,1]    // 00000003CBE4: D3B14010 10020922
	v_pk_mul_f32 v[14:15], v[10:11], v[2:3] op_sel_hi:[0,1]    // 00000003CBEC: D3B1400E 1002050A
	v_mov_b32_e32 v40, v39                                     // 00000003CBF4: 7E500327
	v_mov_b32_e32 v2, v11                                      // 00000003CBF8: 7E04030B
	v_mov_b32_e32 v4, v30                                      // 00000003CBFC: 7E08031E
	v_mov_b32_e32 v5, v32                                      // 00000003CC00: 7E0A0320
	v_mov_b32_e32 v26, v60                                     // 00000003CC04: 7E34033C
	v_mov_b32_e32 v27, v58                                     // 00000003CC08: 7E36033A
	v_pk_fma_f32 v[28:29], v[6:7], v[14:15], v[26:27] op_sel_hi:[0,1,1]// 00000003CC0C: D3B0401C 146A1D06
	v_mov_b32_e32 v14, v22                                     // 00000003CC14: 7E1C0316
	v_mov_b32_e32 v15, v24                                     // 00000003CC18: 7E1E0318
	v_pk_mul_f32 v[26:27], v[12:13], v[14:15] op_sel_hi:[0,1]  // 00000003CC1C: D3B1401A 10021D0C
	v_pk_mul_f32 v[4:5], v[2:3], v[4:5] op_sel_hi:[0,1]        // 00000003CC24: D3B14004 10020902
	v_mov_b32_e32 v14, v7                                      // 00000003CC2C: 7E1C0307
	v_pk_fma_f32 v[4:5], v[14:15], v[4:5], v[28:29] op_sel_hi:[0,1,1]// 00000003CC30: D3B04004 1472090E
	v_pk_fma_f32 v[4:5], v[8:9], v[26:27], v[4:5] op_sel_hi:[0,1,1]// 00000003CC38: D3B04004 14123508
	v_mov_b32_e32 v24, v23                                     // 00000003CC40: 7E300317
	v_mov_b32_e32 v30, v9                                      // 00000003CC44: 7E3C0309
	v_pk_fma_f32 v[26:27], v[30:31], v[16:17], v[4:5] op_sel_hi:[0,1,1]// 00000003CC48: D3B0401A 1412211E
	v_pk_mul_f32 v[4:5], v[12:13], v[24:25] op_sel_hi:[0,1]    // 00000003CC50: D3B14004 1002310C
	v_pk_mul_f32 v[10:11], v[10:11], v[40:41] op_sel_hi:[0,1]  // 00000003CC58: D3B1400A 1002510A
	v_mov_b32_e32 v32, v31                                     // 00000003CC60: 7E40031F
	v_mov_b32_e32 v58, v61                                     // 00000003CC64: 7E74033D
	v_pk_fma_f32 v[6:7], v[6:7], v[10:11], v[58:59] op_sel_hi:[0,1,1]// 00000003CC68: D3B04006 14EA1506
	v_pk_mul_f32 v[2:3], v[2:3], v[32:33] op_sel_hi:[0,1]      // 00000003CC70: D3B14002 10024102
	s_waitcnt lgkmcnt(0)                                       // 00000003CC78: BF8CC07F
	s_barrier                                                  // 00000003CC7C: BF8A0000
	s_waitcnt lgkmcnt(0)                                       // 00000003CC80: BF8CC07F
	s_barrier                                                  // 00000003CC84: BF8A0000
	s_waitcnt lgkmcnt(0)                                       // 00000003CC88: BF8CC07F
	s_barrier                                                  // 00000003CC8C: BF8A0000
	v_pk_fma_f32 v[2:3], v[14:15], v[2:3], v[6:7] op_sel_hi:[0,1,1]// 00000003CC90: D3B04002 141A050E
	v_pk_fma_f32 v[28:29], v[8:9], v[4:5], v[2:3] op_sel_hi:[0,1,1]// 00000003CC98: D3B0401C 140A0908
	ds_read_b128 v[2:5], v70 offset:8192                       // 00000003CCA0: D9FE2000 02000046
	s_waitcnt vmcnt(9) lgkmcnt(0)                              // 00000003CCA8: BF8C0079
	v_mfma_f32_16x16x32_fp8_fp8 v[6:9], v[100:101], v[2:3], 0  // 00000003CCAC: D3F30006 02020564
	v_mfma_f32_16x16x32_fp8_fp8 v[6:9], v[102:103], v[4:5], v[6:9]// 00000003CCB4: D3F30006 041A0966
	ds_read_b128 v[2:5], v69 offset:8192                       // 00000003CCBC: D9FE2000 02000045
	s_waitcnt vmcnt(8) lgkmcnt(0)                              // 00000003CCC4: BF8C0078
	v_mfma_f32_16x16x32_fp8_fp8 v[6:9], v[96:97], v[2:3], v[6:9]// 00000003CCC8: D3F30006 041A0560
	v_mfma_f32_16x16x32_fp8_fp8 v[14:17], v[98:99], v[4:5], v[6:9]// 00000003CCD0: D3F3000E 041A0962
	ds_read_b128 v[2:5], v68 offset:8192                       // 00000003CCD8: D9FE2000 02000044
	s_waitcnt vmcnt(7) lgkmcnt(0)                              // 00000003CCE0: BF8C0077
	v_mfma_f32_16x16x32_fp8_fp8 v[6:9], v[92:93], v[2:3], 0    // 00000003CCE4: D3F30006 0202055C
	s_waitcnt lgkmcnt(0)                                       // 00000003CCEC: BF8CC07F
	s_barrier                                                  // 00000003CCF0: BF8A0000
	v_mfma_f32_16x16x32_fp8_fp8 v[6:9], v[94:95], v[4:5], v[6:9]// 00000003CCF4: D3F30006 041A095E
	ds_read_b128 v[2:5], v67 offset:8192                       // 00000003CCFC: D9FE2000 02000043
	s_waitcnt vmcnt(6) lgkmcnt(0)                              // 00000003CD04: BF8C0076
	v_mfma_f32_16x16x32_fp8_fp8 v[6:9], v[88:89], v[2:3], v[6:9]// 00000003CD08: D3F30006 041A0558
	s_waitcnt lgkmcnt(0)                                       // 00000003CD10: BF8CC07F
	s_barrier                                                  // 00000003CD14: BF8A0000
	v_mfma_f32_16x16x32_fp8_fp8 v[10:13], v[90:91], v[4:5], v[6:9]// 00000003CD18: D3F3000A 041A095A
	s_nop 3                                                    // 00000003CD20: BF800003
	ds_read_b128 v[4:7], v66 offset:8192                       // 00000003CD24: D9FE2000 04000042
	s_lshl_b32 s10, s27, 6                                     // 00000003CD2C: 8E0A861B
	s_waitcnt vmcnt(5) lgkmcnt(0)                              // 00000003CD30: BF8C0075
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[84:85], v[4:5], 0  // 00000003CD34: D3F30016 02020954
	s_waitcnt lgkmcnt(0)                                       // 00000003CD3C: BF8CC07F
	s_barrier                                                  // 00000003CD40: BF8A0000
	ds_read_b128 v[2:5], v65 offset:8192                       // 00000003CD44: D9FE2000 02000041
	v_mfma_f32_16x16x32_fp8_fp8 v[6:9], v[86:87], v[6:7], v[22:25]// 00000003CD4C: D3F30006 045A0D56
	v_mov_b32_e32 v20, v19                                     // 00000003CD54: 7E280313
	v_pk_mul_f32 v[32:33], v[34:35], v[20:21] op_sel_hi:[0,1]  // 00000003CD58: D3B14020 10022922
	s_waitcnt vmcnt(4) lgkmcnt(0)                              // 00000003CD60: BF8C0074
	v_mfma_f32_16x16x32_fp8_fp8 v[6:9], v[80:81], v[2:3], v[6:9]// 00000003CD64: D3F30006 041A0550
	s_barrier                                                  // 00000003CD6C: BF8A0000
	ds_read_b128 v[18:21], v64 offset:8192                     // 00000003CD70: D9FE2000 12000040
	s_waitcnt lgkmcnt(0)                                       // 00000003CD78: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[6:9], v[82:83], v[4:5], v[6:9]// 00000003CD7C: D3F30006 041A0952
	s_barrier                                                  // 00000003CD84: BF8A0000
	ds_read_b128 v[2:5], v63 offset:8192                       // 00000003CD88: D9FE2000 0200003F
	s_waitcnt vmcnt(3) lgkmcnt(0)                              // 00000003CD90: BF8C0073
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[76:77], v[18:19], 0// 00000003CD94: D3F30016 0202254C
	s_barrier                                                  // 00000003CD9C: BF8A0000
	s_waitcnt lgkmcnt(0)                                       // 00000003CDA0: BF8CC07F
	s_barrier                                                  // 00000003CDA4: BF8A0000
	v_mfma_f32_16x16x32_fp8_fp8 v[18:21], v[78:79], v[20:21], v[22:25]// 00000003CDA8: D3F30012 045A294E
	s_waitcnt lgkmcnt(0)                                       // 00000003CDB0: BF8CC07F
	s_barrier                                                  // 00000003CDB4: BF8A0000
	s_nop 0                                                    // 00000003CDB8: BF800000
	v_pk_fma_f32 v[22:23], v[30:31], v[32:33], v[28:29] op_sel_hi:[0,1,1]// 00000003CDBC: D3B04016 1472411E
	s_waitcnt vmcnt(2)                                         // 00000003CDC4: BF8C0F72
	v_mfma_f32_16x16x32_fp8_fp8 v[18:21], v[72:73], v[2:3], v[18:21]// 00000003CDC8: D3F30012 044A0548
	v_mov_b32_e32 v2, v14                                      // 00000003CDD0: 7E04030E
	v_mov_b32_e32 v3, v16                                      // 00000003CDD4: 7E060310
	s_waitcnt vmcnt(0)                                         // 00000003CDD8: BF8C0F70
	v_pk_mul_f32 v[24:25], v[54:55], v[2:3] op_sel_hi:[0,1]    // 00000003CDDC: D3B14018 10020536
	v_mfma_f32_16x16x32_fp8_fp8 v[2:5], v[74:75], v[4:5], v[18:21]// 00000003CDE4: D3F30002 044A094A
	s_nop 2                                                    // 00000003CDEC: BF800002
	v_fma_f32 v18, v42, v24, v26                               // 00000003CDF0: D1CB0012 046A312A
	v_fma_f32 v19, v42, v25, v27                               // 00000003CDF8: D1CB0013 046E332A
	v_mov_b32_e32 v16, v15                                     // 00000003CE00: 7E20030F
	v_pk_mul_f32 v[14:15], v[54:55], v[16:17] op_sel_hi:[0,1]  // 00000003CE04: D3B1400E 10022136
	v_pk_fma_f32 v[16:17], v[42:43], v[14:15], v[22:23] op_sel_hi:[0,1,1]// 00000003CE0C: D3B04010 145A1D2A
	v_mov_b32_e32 v14, v10                                     // 00000003CE14: 7E1C030A
	v_mov_b32_e32 v15, v12                                     // 00000003CE18: 7E1E030C
	v_pk_mul_f32 v[14:15], v[54:55], v[14:15] op_sel:[1,0]     // 00000003CE1C: D3B1480E 18021D36
	v_mov_b32_e32 v10, v43                                     // 00000003CE24: 7E14032B
	v_pk_fma_f32 v[14:15], v[10:11], v[14:15], v[18:19] op_sel_hi:[0,1,1]// 00000003CE28: D3B0400E 144A1D0A
	v_mov_b32_e32 v12, v11                                     // 00000003CE30: 7E18030B
	v_pk_mul_f32 v[12:13], v[54:55], v[12:13] op_sel:[1,0]     // 00000003CE34: D3B1480C 18021936
	s_nop 0                                                    // 00000003CE3C: BF800000
	v_pk_fma_f32 v[12:13], v[10:11], v[12:13], v[16:17] op_sel_hi:[0,1,1]// 00000003CE40: D3B0400C 1442190A
	v_mov_b32_e32 v10, v6                                      // 00000003CE48: 7E140306
	v_mov_b32_e32 v11, v8                                      // 00000003CE4C: 7E160308
	v_pk_mul_f32 v[10:11], v[56:57], v[10:11] op_sel_hi:[0,1]  // 00000003CE50: D3B1400A 10021538
	v_pk_fma_f32 v[10:11], v[44:45], v[10:11], v[14:15] op_sel_hi:[0,1,1]// 00000003CE58: D3B0400A 143A152C
	v_mov_b32_e32 v8, v7                                       // 00000003CE60: 7E100307
	v_pk_mul_f32 v[6:7], v[56:57], v[8:9] op_sel_hi:[0,1]      // 00000003CE64: D3B14006 10021138
	v_pk_fma_f32 v[6:7], v[44:45], v[6:7], v[12:13] op_sel_hi:[0,1,1]// 00000003CE6C: D3B04006 14320D2C
	v_mov_b32_e32 v14, v57                                     // 00000003CE74: 7E1C0339
	v_mov_b32_e32 v8, v2                                       // 00000003CE78: 7E100302
	v_mov_b32_e32 v9, v4                                       // 00000003CE7C: 7E120304
	v_pk_mul_f32 v[12:13], v[14:15], v[8:9] op_sel_hi:[0,1]    // 00000003CE80: D3B1400C 1002110E
	v_mov_b32_e32 v8, v45                                      // 00000003CE88: 7E10032D
	v_mov_b32_e32 v4, v3                                       // 00000003CE8C: 7E080303
	v_pk_mul_f32 v[4:5], v[14:15], v[4:5] op_sel_hi:[0,1]      // 00000003CE90: D3B14004 1002090E
	v_pk_fma_f32 v[2:3], v[8:9], v[12:13], v[10:11] op_sel_hi:[0,1,1]// 00000003CE98: D3B04002 142A1908
	v_pk_fma_f32 v[4:5], v[8:9], v[4:5], v[6:7] op_sel_hi:[0,1,1]// 00000003CEA0: D3B04004 141A0908
	s_add_i32 s1, s13, -1                                      // 00000003CEA8: 8101C10D
	s_ashr_i32 s0, s1, 31                                      // 00000003CEAC: 90009F01
	s_mul_hi_i32 s2, s12, s18                                  // 00000003CEB0: 9682120C
	s_mul_i32 s12, s12, s18                                    // 00000003CEB4: 920C120C
	s_add_u32 s1, s1, s12                                      // 00000003CEB8: 80010C01
	s_addc_u32 s0, s0, s2                                      // 00000003CEBC: 82000200
	s_add_u32 s11, s1, 1                                       // 00000003CEC0: 800B8101
	s_addc_u32 s3, s0, 0                                       // 00000003CEC4: 82038000
	s_and_b32 s2, s11, 0x80000000                              // 00000003CEC8: 8602FF0B 80000000
	s_mov_b64 s[0:1], 0x80000000                               // 00000003CED0: BE8001FF 80000000
	s_cmp_eq_u64 s[2:3], s[0:1]                                // 00000003CED8: BF120002
	s_cselect_b64 s[0:1], -1, 0                                // 00000003CEDC: 858080C1
	s_cmp_gt_i32 s3, 0                                         // 00000003CEE0: BF028003
	s_cselect_b64 s[2:3], -1, 0                                // 00000003CEE4: 858280C1
	s_or_b64 s[6:7], s[0:1], s[2:3]                            // 00000003CEE8: 87860200
	s_cmp_lg_u32 s30, 1                                        // 00000003CEEC: BF07811E
	s_mov_b64 s[8:9], -1                                       // 00000003CEF0: BE8801C1
	v_lshrrev_b32_e32 v10, 4, v62                              // 00000003CEF4: 20147C84
	v_cmp_o_f32_e64 s[2:3], v5, v5                             // 00000003CEF8: D0470002 00020B05
	v_cmp_o_f32_e64 s[4:5], v4, v4                             // 00000003CF00: D0470004 00020904
	v_cmp_o_f32_e32 vcc, v3, v3                                // 00000003CF08: 7C8E0703
	v_cmp_o_f32_e64 s[0:1], v2, v2                             // 00000003CF0C: D0470000 00020502
	v_lshlrev_b32_e32 v11, 2, v62                              // 00000003CF14: 24167C82
	s_cbranch_scc1 3                                           // 00000003CF18: BF850003 <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_+0x1328>
	s_andn2_b64 vcc, exec, s[8:9]                              // 00000003CF1C: 89EA087E
	s_cbranch_vccz 97                                          // 00000003CF20: BF860061 <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_+0x14a8>
	s_endpgm                                                   // 00000003CF24: BF810000
	s_and_b64 s[8:9], s[6:7], exec                             // 00000003CF28: 86887E06
	s_cselect_b32 s8, 0x7fffffff, s11                          // 00000003CF2C: 85080BFF 7FFFFFFF
	v_readfirstlane_b32 s12, v0                                // 00000003CF34: 7E180500
	s_lshr_b32 s9, s12, 4                                      // 00000003CF38: 8F09840C
	s_and_b32 s13, s9, 0x1fffff0                               // 00000003CF3C: 860DFF09 01FFFFF0
	v_or_b32_e32 v9, s13, v1                                   // 00000003CF44: 2812020D
	s_waitcnt vmcnt(63) expcnt(7) lgkmcnt(15)                  // 00000003CF48: BF8CCF7F
	s_barrier                                                  // 00000003CF4C: BF8A0000
	s_waitcnt lgkmcnt(0)                                       // 00000003CF50: BF8CC07F
	s_barrier                                                  // 00000003CF54: BF8A0000
	v_mov_b32_e32 v6, 1                                        // 00000003CF58: 7E0C0281
	v_and_b32_sdwa v7, v3, v6 dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:WORD_1 src1_sel:DWORD// 00000003CF5C: 260E0CF9 06050603
	v_and_b32_sdwa v8, v2, v6 dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:WORD_1 src1_sel:DWORD// 00000003CF64: 26100CF9 06050602
	s_movk_i32 s13, 0x7fff                                     // 00000003CF6C: B00D7FFF
	v_add3_u32 v7, v3, v7, s13                                 // 00000003CF70: D1FF0007 00360F03
	v_add3_u32 v8, v2, v8, s13                                 // 00000003CF78: D1FF0008 00361102
	v_lshrrev_b32_e32 v8, 16, v8                               // 00000003CF80: 20101090
	v_lshrrev_b32_e32 v12, 16, v7                              // 00000003CF84: 20180E90
	v_and_b32_sdwa v7, v5, v6 dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:WORD_1 src1_sel:DWORD// 00000003CF88: 260E0CF9 06050605
	v_and_b32_sdwa v6, v4, v6 dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:WORD_1 src1_sel:DWORD// 00000003CF90: 260C0CF9 06050604
	v_add3_u32 v7, v5, v7, s13                                 // 00000003CF98: D1FF0007 00360F05
	v_add3_u32 v6, v4, v6, s13                                 // 00000003CFA0: D1FF0006 00360D04
	v_and_b32_e32 v7, 0xffff0000, v7                           // 00000003CFA8: 260E0EFF FFFF0000
	v_and_b32_e32 v6, 0xffff0000, v6                           // 00000003CFB0: 260C0CFF FFFF0000
	v_mov_b32_e32 v13, 0x7fff0000                              // 00000003CFB8: 7E1A02FF 7FFF0000
	v_cndmask_b32_e64 v7, v13, v7, s[2:3]                      // 00000003CFC0: D1000007 000A0F0D
	v_cndmask_b32_e64 v6, v13, v6, s[4:5]                      // 00000003CFC8: D1000006 00120D0D
	v_mov_b32_e32 v13, 0x7fff                                  // 00000003CFD0: 7E1A02FF 00007FFF
	v_cndmask_b32_e32 v12, v13, v12, vcc                       // 00000003CFD8: 0018190D
	v_cndmask_b32_e64 v8, v13, v8, s[0:1]                      // 00000003CFDC: D1000008 0002110D
	v_or_b32_e32 v7, v7, v12                                   // 00000003CFE4: 280E1907
	v_or_b32_e32 v6, v6, v8                                    // 00000003CFE8: 280C1106
	s_lshr_b32 s0, s12, 1                                      // 00000003CFEC: 8F00810C
	s_and_b32 s0, s0, 0x60                                     // 00000003CFF0: 8600FF00 00000060
	v_lshlrev_b32_e32 v8, 3, v10                               // 00000003CFF8: 24101483
	v_lshlrev_b32_e32 v9, 7, v9                                // 00000003CFFC: 24121287
	v_add3_u32 v8, s0, v8, v9                                  // 00000003D000: D1FF0008 04261000
	ds_write_b64 v8, v[6:7]                                    // 00000003D008: D89A0000 00000608
	s_waitcnt lgkmcnt(0)                                       // 00000003D010: BF8CC07F
	s_barrier                                                  // 00000003D014: BF8A0000
	v_and_b32_e32 v8, 60, v11                                  // 00000003D018: 261016BC
	s_and_b32 s0, s9, 0xffffffc                                // 00000003D01C: 8600FF09 0FFFFFFC
	v_add_u32_e32 v9, s0, v10                                  // 00000003D024: 68121400
	v_lshlrev_b32_e32 v6, 1, v8                                // 00000003D028: 240C1081
	v_lshl_or_b32 v6, v9, 7, v6                                // 00000003D02C: D2000006 04190F09
	ds_read_b64 v[6:7], v6                                     // 00000003D034: D8EC0000 06000006
	v_add_u32_e32 v9, s14, v9                                  // 00000003D03C: 6812120E
	v_or_b32_e32 v8, s10, v8                                   // 00000003D040: 2810100A
	v_mad_u64_u32 v[8:9], s[0:1], v9, s18, v[8:9]              // 00000003D044: D1E80008 04202509
	v_cmp_lt_i32_e32 vcc, -1, v8                               // 00000003D04C: 7D8210C1
	s_add_i32 s0, s8, -2                                       // 00000003D050: 8100C208
	v_cmp_ge_i32_e64 s[0:1], s0, v8                            // 00000003D054: D0C60000 00021000
	s_and_b64 s[4:5], vcc, s[0:1]                              // 00000003D05C: 8684006A
	s_mov_b64 s[2:3], 0                                        // 00000003D060: BE820180
	s_and_saveexec_b64 s[0:1], s[4:5]                          // 00000003D064: BE802004
	s_xor_b64 s[0:1], exec, s[0:1]                             // 00000003D068: 8880007E
	s_cbranch_execnz 105                                       // 00000003D06C: BF890069 <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_+0x1614>
	s_andn2_saveexec_b64 s[4:5], s[0:1]                        // 00000003D070: BE842300
	s_cbranch_execnz 114                                       // 00000003D074: BF890072 <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_+0x1640>
	s_or_b64 exec, exec, s[4:5]                                // 00000003D078: 87FE047E
	s_and_saveexec_b64 s[0:1], s[2:3]                          // 00000003D07C: BE802002
	s_cbranch_execz 6                                          // 00000003D080: BF880006 <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_+0x149c>
	v_ashrrev_i32_e32 v9, 31, v8                               // 00000003D084: 2212109F
	v_lshl_add_u64 v[8:9], v[8:9], 1, s[16:17]                 // 00000003D088: D2080008 00410308
	s_waitcnt lgkmcnt(0)                                       // 00000003D090: BF8CC07F
	global_atomic_pk_add_bf16 v[8:9], v7, off offset:4         // 00000003D094: DD488004 007F0708
	s_or_b64 exec, exec, s[0:1]                                // 00000003D09C: 87FE007E
	s_mov_b64 vcc, exec                                        // 00000003D0A0: BEEA017E
	s_cbranch_execnz 65439                                     // 00000003D0A4: BF89FF9F <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_+0x1324>
	v_readfirstlane_b32 s1, v0                                 // 00000003D0A8: 7E020500
	s_lshr_b32 s0, s1, 4                                       // 00000003D0AC: 8F008401
	s_and_b32 s2, s0, 0x1fffff0                                // 00000003D0B0: 8602FF00 01FFFFF0
	s_waitcnt lgkmcnt(0)                                       // 00000003D0B8: BF8CC07F
	v_or_b32_e32 v6, s2, v1                                    // 00000003D0BC: 280C0202
	s_waitcnt vmcnt(63) expcnt(7) lgkmcnt(15)                  // 00000003D0C0: BF8CCF7F
	s_barrier                                                  // 00000003D0C4: BF8A0000
	s_waitcnt lgkmcnt(0)                                       // 00000003D0C8: BF8CC07F
	s_barrier                                                  // 00000003D0CC: BF8A0000
	v_mov_b32_e32 v0, 1                                        // 00000003D0D0: 7E000281
	v_and_b32_sdwa v1, v3, v0 dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:WORD_1 src1_sel:DWORD// 00000003D0D4: 260200F9 06050603
	v_and_b32_sdwa v7, v2, v0 dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:WORD_1 src1_sel:DWORD// 00000003D0DC: 260E00F9 06050602
	s_movk_i32 s2, 0x7fff                                      // 00000003D0E4: B0027FFF
	v_add3_u32 v1, v3, v1, s2                                  // 00000003D0E8: D1FF0001 000A0303
	v_add3_u32 v7, v2, v7, s2                                  // 00000003D0F0: D1FF0007 000A0F02
	v_lshrrev_b32_e32 v7, 16, v7                               // 00000003D0F8: 200E0E90
	v_lshrrev_b32_e32 v8, 16, v1                               // 00000003D0FC: 20100290
	v_and_b32_sdwa v1, v5, v0 dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:WORD_1 src1_sel:DWORD// 00000003D100: 260200F9 06050605
	v_and_b32_sdwa v0, v4, v0 dst_sel:DWORD dst_unused:UNUSED_PAD src0_sel:WORD_1 src1_sel:DWORD// 00000003D108: 260000F9 06050604
	v_add3_u32 v1, v5, v1, s2                                  // 00000003D110: D1FF0001 000A0305
	v_add3_u32 v0, v4, v0, s2                                  // 00000003D118: D1FF0000 000A0104
	v_and_b32_e32 v1, 0xffff0000, v1                           // 00000003D120: 260202FF FFFF0000
	v_and_b32_e32 v0, 0xffff0000, v0                           // 00000003D128: 260000FF FFFF0000
	v_mov_b32_e32 v9, 0x7fff0000                               // 00000003D130: 7E1202FF 7FFF0000
	v_cmp_o_f32_e32 vcc, v5, v5                                // 00000003D138: 7C8E0B05
	s_nop 1                                                    // 00000003D13C: BF800001
	v_cndmask_b32_e32 v1, v9, v1, vcc                          // 00000003D140: 00020309
	v_cmp_o_f32_e32 vcc, v4, v4                                // 00000003D144: 7C8E0904
	s_nop 1                                                    // 00000003D148: BF800001
	v_cndmask_b32_e32 v0, v9, v0, vcc                          // 00000003D14C: 00000109
	v_mov_b32_e32 v4, 0x7fff                                   // 00000003D150: 7E0802FF 00007FFF
	v_cmp_o_f32_e32 vcc, v3, v3                                // 00000003D158: 7C8E0703
	s_nop 1                                                    // 00000003D15C: BF800001
	v_cndmask_b32_e32 v3, v4, v8, vcc                          // 00000003D160: 00061104
	v_cmp_o_f32_e32 vcc, v2, v2                                // 00000003D164: 7C8E0502
	s_nop 1                                                    // 00000003D168: BF800001
	v_cndmask_b32_e32 v2, v4, v7, vcc                          // 00000003D16C: 00040F04
	v_or_b32_e32 v1, v1, v3                                    // 00000003D170: 28020701
	v_or_b32_e32 v0, v0, v2                                    // 00000003D174: 28000500
	s_lshr_b32 s1, s1, 1                                       // 00000003D178: 8F018101
	s_and_b32 s1, s1, 0x60                                     // 00000003D17C: 8601FF01 00000060
	v_lshlrev_b32_e32 v2, 3, v10                               // 00000003D184: 24041483
	v_lshlrev_b32_e32 v3, 7, v6                                // 00000003D188: 24060C87
	v_add3_u32 v2, s1, v2, v3                                  // 00000003D18C: D1FF0002 040E0401
	ds_write_b64 v2, v[0:1]                                    // 00000003D194: D89A0000 00000002
	s_waitcnt lgkmcnt(0)                                       // 00000003D19C: BF8CC07F
	s_barrier                                                  // 00000003D1A0: BF8A0000
	v_and_b32_e32 v2, 60, v11                                  // 00000003D1A4: 260416BC
	s_and_b32 s0, s0, 0xffffffc                                // 00000003D1A8: 8600FF00 0FFFFFFC
	v_add_u32_e32 v3, s0, v10                                  // 00000003D1B0: 68061400
	v_lshlrev_b32_e32 v0, 1, v2                                // 00000003D1B4: 24000481
	v_lshl_or_b32 v0, v3, 7, v0                                // 00000003D1B8: D2000000 04010F03
	ds_read_b64 v[0:1], v0                                     // 00000003D1C0: D8EC0000 00000000
	v_add_u32_e32 v3, s14, v3                                  // 00000003D1C8: 6806060E
	v_or_b32_e32 v2, s10, v2                                   // 00000003D1CC: 2804040A
	v_mul_lo_u32 v3, v3, s18                                   // 00000003D1D0: D2850003 00002503
	s_lshl_b32 s2, s11, 1                                      // 00000003D1D8: 8E02810B
	s_and_b64 s[0:1], s[6:7], exec                             // 00000003D1DC: 86807E06
	s_cselect_b32 s18, -2, s2                                  // 00000003D1E0: 851202C2
	s_mov_b32 s19, 0x20000                                     // 00000003D1E4: BE9300FF 00020000
	v_add_lshl_u32 v2, v2, v3, 1                               // 00000003D1EC: D1FE0002 02060702
	s_waitcnt lgkmcnt(0)                                       // 00000003D1F4: BF8CC07F
	buffer_store_dwordx2 v[0:1], v2, s[16:19], 0 offen sc0 nt sc1// 00000003D1F8: E076D000 80040002
	s_endpgm                                                   // 00000003D200: BF810000
	s_load_dwordx8 s[4:11], s[0:1], 0x0                        // 00000003D204: C00E0100 00000000
	s_mov_b64 vcc, 0                                           // 00000003D20C: BEEA0180
	s_branch 64376                                             // 00000003D210: BF82FB78 <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_+0x3f4>
	v_mov_b32_e32 v9, 0                                        // 00000003D214: 7E120280
	v_lshl_add_u64 v[12:13], v[8:9], 1, s[16:17]               // 00000003D218: D208000C 00410308
	s_waitcnt lgkmcnt(0)                                       // 00000003D220: BF8CC07F
	global_atomic_pk_add_bf16 v[12:13], v6, off                // 00000003D224: DD488000 007F060C
	s_add_i32 s2, s8, -4                                       // 00000003D22C: 8102C408
	v_cmp_ge_i32_e32 vcc, s2, v8                               // 00000003D230: 7D8C1002
	s_and_b64 s[2:3], vcc, exec                                // 00000003D234: 86827E6A
	s_andn2_saveexec_b64 s[4:5], s[0:1]                        // 00000003D238: BE842300
	s_cbranch_execz 65422                                      // 00000003D23C: BF88FF8E <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_+0x1478>
	v_cmp_lt_i32_e32 vcc, -3, v8                               // 00000003D240: 7D8210C3
	s_add_i32 s8, s8, -4                                       // 00000003D244: 8108C408
	v_cmp_ge_i32_e64 s[0:1], s8, v8                            // 00000003D248: D0C60000 00021008
	s_and_b64 s[8:9], vcc, s[0:1]                              // 00000003D250: 8688006A
	s_andn2_b64 s[0:1], s[2:3], exec                           // 00000003D254: 89807E02
	s_and_b64 s[2:3], s[8:9], exec                             // 00000003D258: 86827E08
	s_or_b64 s[2:3], s[0:1], s[2:3]                            // 00000003D25C: 87820200
	s_or_b64 exec, exec, s[4:5]                                // 00000003D260: 87FE047E
	s_and_saveexec_b64 s[0:1], s[2:3]                          // 00000003D264: BE802002
	s_cbranch_execnz 65414                                     // 00000003D268: BF89FF86 <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_+0x1484>
	s_branch 65419                                             // 00000003D26C: BF82FF8B <_ZN7ck_tile6kentryINS_11kernel_attrILb0EEELi2ENS_21QuantGemmMultiDKernelINS_21GemmTile1DPartitionerINS_13TileGemmShapeINS_8sequenceIJLi16ELi64ELi512EEEENS6_IJLi1ELi4ELi1EEEENS6_IJLi16ELi16ELi64EEEELb0ELb0EEEEENS_26WPABQuantBPipelineAgBgCrV2INS_28GemmQuantPipelineProblemBaseIDB8_fSE_ffSA_NS_19TileGemmQuantTraitsILb1ELb0ELb0ELb0ELb0ELb1ENS_13tensor_layout4gemm8RowMajorENSH_11ColumnMajorESI_LNS_9QuantTypeE4ESI_SJ_Lb1ELb1ELb0ELi16ELb0EEENS_15QuantGroupShapeINS6_IJLi1ELi1ELi128EEEEEENSM_INS6_IJLi1ELi128ELi128EEEEEELb1ESE_LNS_21GemmPipelineSchedulerE1ELb1ELNS_10TailNumberE1ELNS_10CastPolicyE1EEENS_33GemmWPABQuantPipelineAgBgCrPolicyEEENS_16CShuffleEpilogueINS_23CShuffleEpilogueProblemISE_SE_NS_5tupleIJEEEfDF16bS10_SI_NS_12element_wise11PassThroughELi16ELi64ELi1ELi4ELi16ELi16ELi64ELb1ELi1ELb0ELi1ELi1ELb0EvvLb0EfDF16bLb0EEEvEELSK_4ELb0EEEJNS_25QuantGemmMultiDKernelArgsILi0EEEEEENSt9enable_ifIXnt26kattr_no_packed_fp32_ops_vIT_EEvE4typeEDpT2_+0x149c>
		...
