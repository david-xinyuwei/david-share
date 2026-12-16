
analysis/isa/module_gemm_a8w8_blockscale_bpreshuffle_4.hsaco:	file format elf64-amdgpu

Disassembly of section .text:

0000000000008e00 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE7ELi256ELi1ELi128ELi128ELi16ELi64ELi256ELi16ELi16ELi16ELi16ELi1ELi1ENS_8SequenceIJLi16ELi16ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi1ELi1ENSE_IJLi1ELi16ELi1ELi16EEEENSE_IJLi4EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE>:
	s_load_dwordx4 s[8:11], s[0:1], 0x10                       // 000000008E00: C00A0200 00000010
	s_load_dword s19, s[0:1], 0x40                             // 000000008E08: C00204C0 00000040
	s_load_dwordx2 s[16:17], s[0:1], 0x80                      // 000000008E10: C0060400 00000080
	s_load_dwordx4 s[12:15], s[0:1], 0x58                      // 000000008E18: C00A0300 00000058
	s_load_dwordx4 s[4:7], s[0:1], 0x70                        // 000000008E20: C00A0100 00000070
	s_getpc_b64 s[20:21]                                       // 000000008E28: BE941C00
	s_add_u32 s20, s20, 0xffffe314                             // 000000008E2C: 8014FF14 FFFFE314
	s_addc_u32 s21, s21, -1                                    // 000000008E34: 8215FF15 FFFFFFFF
	s_load_dword s18, s[20:21], 0x0                            // 000000008E3C: C002048A 00000000
	s_waitcnt lgkmcnt(0)                                       // 000000008E44: BF8CC07F
	s_add_i32 s33, s8, -1                                      // 000000008E48: 8121C108
	s_cmp_lt_u32 s33, 16                                       // 000000008E4C: BF0A9021
	s_mov_b32 s34, 0                                           // 000000008E50: BEA20080
	s_cbranch_scc1 35                                          // 000000008E54: BF850023 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE7ELi256ELi1ELi128ELi128ELi16ELi64ELi256ELi16ELi16ELi16ELi16ELi1ELi1ENS_8SequenceIJLi16ELi16ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi1ELi1ENSE_IJLi1ELi16ELi1ELi16EEEENSE_IJLi4EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0xe4>
	s_add_i32 s3, s9, -1                                       // 000000008E58: 8103C109
	s_cmp_lt_u32 s3, 64                                        // 000000008E5C: BF0AC003
	s_mov_b32 s20, 0                                           // 000000008E60: BE940080
	s_cbranch_scc1 112                                         // 000000008E64: BF850070 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE7ELi256ELi1ELi128ELi128ELi16ELi64ELi256ELi16ELi16ELi16ELi16ELi1ELi1ENS_8SequenceIJLi16ELi16ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi1ELi1ENSE_IJLi1ELi16ELi1ELi16EEEENSE_IJLi4EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x228>
	s_add_i32 s3, s8, 15                                       // 000000008E68: 81038F08
	s_ashr_i32 s20, s3, 31                                     // 000000008E6C: 90149F03
	s_lshr_b32 s20, s20, 28                                    // 000000008E70: 8F149C14
	s_add_i32 s3, s3, s20                                      // 000000008E74: 81031403
	s_ashr_i32 s21, s3, 4                                      // 000000008E78: 90158403
	s_add_i32 s3, s9, 63                                       // 000000008E7C: 8103BF09
	s_ashr_i32 s20, s3, 31                                     // 000000008E80: 90149F03
	s_lshr_b32 s20, s20, 26                                    // 000000008E84: 8F149A14
	s_add_i32 s3, s3, s20                                      // 000000008E88: 81031403
	s_ashr_i32 s20, s3, 6                                      // 000000008E8C: 90148603
	s_mul_i32 s3, s20, s21                                     // 000000008E90: 92031514
	s_add_i32 s23, s3, 7                                       // 000000008E94: 81178703
	s_ashr_i32 s22, s23, 31                                    // 000000008E98: 90169F17
	s_lshr_b32 s22, s22, 29                                    // 000000008E9C: 8F169D16
	s_add_i32 s23, s23, s22                                    // 000000008EA0: 81171617
	s_ashr_i32 s22, s23, 3                                     // 000000008EA4: 90168317
	s_and_b32 s23, s23, -8                                     // 000000008EA8: 8617C817
	s_sub_i32 s23, s3, s23                                     // 000000008EAC: 81971703
	s_add_i32 s23, s23, 8                                      // 000000008EB0: 81178817
	s_ashr_i32 s3, s2, 31                                      // 000000008EB4: 90039F02
	s_lshr_b32 s3, s3, 29                                      // 000000008EB8: 8F039D03
	s_add_i32 s26, s2, s3                                      // 000000008EBC: 811A0302
	s_and_b32 s3, s26, -8                                      // 000000008EC0: 8603C81A
	s_sub_i32 s25, s2, s3                                      // 000000008EC4: 81990302
	s_cmp_gt_i32 s25, s23                                      // 000000008EC8: BF021719
	s_cbranch_scc1 7                                           // 000000008ECC: BF850007 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE7ELi256ELi1ELi128ELi128ELi16ELi64ELi256ELi16ELi16ELi16ELi16ELi1ELi1ENS_8SequenceIJLi16ELi16ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi1ELi1ENSE_IJLi1ELi16ELi1ELi16EEEENSE_IJLi4EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0xec>
	s_mul_i32 s24, s22, s25                                    // 000000008ED0: 92181916
	s_mov_b64 vcc, exec                                        // 000000008ED4: BEEA017E
	s_ashr_i32 s2, s26, 3                                      // 000000008ED8: 9002831A
	s_cbranch_execz 5                                          // 000000008EDC: BF880005 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE7ELi256ELi1ELi128ELi128ELi16ELi64ELi256ELi16ELi16ELi16ELi16ELi1ELi1ENS_8SequenceIJLi16ELi16ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi1ELi1ENSE_IJLi1ELi16ELi1ELi16EEEENSE_IJLi4EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0xf4>
	s_branch 7                                                 // 000000008EE0: BF820007 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE7ELi256ELi1ELi128ELi128ELi16ELi64ELi256ELi16ELi16ELi16ELi16ELi1ELi1ENS_8SequenceIJLi16ELi16ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi1ELi1ENSE_IJLi1ELi16ELi1ELi16EEEENSE_IJLi4EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x100>
	s_mov_b32 s3, 0                                            // 000000008EE4: BE830080
	s_branch 81                                                // 000000008EE8: BF820051 <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE7ELi256ELi1ELi128ELi128ELi16ELi64ELi256ELi16ELi16ELi16ELi16ELi1ELi1ENS_8SequenceIJLi16ELi16ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi1ELi1ENSE_IJLi1ELi16ELi1ELi16EEEENSE_IJLi4EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x230>
	s_mov_b64 vcc, 0                                           // 000000008EEC: BEEA0180
	s_ashr_i32 s2, s26, 3                                      // 000000008EF0: 9002831A
	s_add_i32 s3, s22, -1                                      // 000000008EF4: 8103C116
	s_mul_i32 s3, s3, s25                                      // 000000008EF8: 92031903
	s_add_i32 s24, s23, s3                                     // 000000008EFC: 81180317
	s_abs_i32 s25, s20                                         // 000000008F00: BE993014
	v_cvt_f32_u32_e32 v1, s25                                  // 000000008F04: 7E020C19
	v_rcp_iflag_f32_e32 v1, v1                                 // 000000008F08: 7E024701
	s_add_i32 s22, s24, s2                                     // 000000008F0C: 81160218
	s_xor_b32 s2, s22, s20                                     // 000000008F10: 88021416
	v_mul_f32_e32 v1, 0x4f7ffffe, v1                           // 000000008F14: 0A0202FF 4F7FFFFE
	v_cvt_u32_f32_e32 v1, v1                                   // 000000008F1C: 7E020F01
	s_abs_i32 s23, s22                                         // 000000008F20: BE973016
	s_sub_i32 s24, 0, s25                                      // 000000008F24: 81981980
	s_ashr_i32 s3, s2, 31                                      // 000000008F28: 90039F02
	v_readfirstlane_b32 s2, v1                                 // 000000008F2C: 7E040501
	s_mul_i32 s24, s24, s2                                     // 000000008F30: 92180218
	s_mul_hi_u32 s24, s2, s24                                  // 000000008F34: 96181802
	s_add_i32 s2, s2, s24                                      // 000000008F38: 81021802
	s_mul_hi_u32 s2, s23, s2                                   // 000000008F3C: 96020217
	s_mul_i32 s24, s2, s25                                     // 000000008F40: 92181902
	s_add_i32 s26, s2, 1                                       // 000000008F44: 811A8102
	s_sub_i32 s23, s23, s24                                    // 000000008F48: 81971817
	s_sub_i32 s24, s23, s25                                    // 000000008F4C: 81981917
	s_cmp_ge_u32 s23, s25                                      // 000000008F50: BF091917
	s_cselect_b32 s2, s26, s2                                  // 000000008F54: 8502021A
	s_cselect_b32 s24, s24, s23                                // 000000008F58: 85181718
	s_add_i32 s23, s2, 1                                       // 000000008F5C: 81178102
	s_cmp_ge_u32 s24, s25                                      // 000000008F60: BF091918
	s_cselect_b32 s23, s23, s2                                 // 000000008F64: 85170217
	s_lshr_b32 s2, s21, 30                                     // 000000008F68: 8F029E15
	s_xor_b32 s23, s23, s3                                     // 000000008F6C: 88170317
	s_add_i32 s2, s21, s2                                      // 000000008F70: 81020215
	s_sub_i32 s3, s23, s3                                      // 000000008F74: 81830317
	s_mul_i32 s23, s3, s20                                     // 000000008F78: 92171403
	s_sub_i32 s23, s22, s23                                    // 000000008F7C: 81971716
	s_and_b32 s22, s2, -4                                      // 000000008F80: 8616C402
	s_sub_i32 s2, s21, s22                                     // 000000008F84: 81821615
	s_cmp_ge_i32 s3, s22                                       // 000000008F88: BF031603
	s_cselect_b32 s22, s2, 4                                   // 000000008F8C: 85168402
	s_ashr_i32 s2, s3, 31                                      // 000000008F90: 90029F03
	s_lshr_b32 s2, s2, 30                                      // 000000008F94: 8F029E02
	s_abs_i32 s25, s22                                         // 000000008F98: BE993016
	v_cvt_f32_u32_e32 v1, s25                                  // 000000008F9C: 7E020C19
	s_add_i32 s2, s3, s2                                       // 000000008FA0: 81020203
	s_and_b32 s2, s2, -4                                       // 000000008FA4: 8602C402
	s_sub_i32 s2, s3, s2                                       // 000000008FA8: 81820203
	v_rcp_iflag_f32_e32 v1, v1                                 // 000000008FAC: 7E024701
	s_mul_i32 s21, s2, s20                                     // 000000008FB0: 92151402
	s_add_i32 s21, s21, s23                                    // 000000008FB4: 81151715
	s_xor_b32 s20, s21, s22                                    // 000000008FB8: 88141615
	v_mul_f32_e32 v1, 0x4f7ffffe, v1                           // 000000008FBC: 0A0202FF 4F7FFFFE
	v_cvt_u32_f32_e32 v1, v1                                   // 000000008FC4: 7E020F01
	s_ashr_i32 s20, s20, 31                                    // 000000008FC8: 90149F14
	s_abs_i32 s24, s21                                         // 000000008FCC: BE983015
	s_sub_i32 s26, 0, s25                                      // 000000008FD0: 819A1980
	v_readfirstlane_b32 s23, v1                                // 000000008FD4: 7E2E0501
	s_mul_i32 s26, s26, s23                                    // 000000008FD8: 921A171A
	s_mul_hi_u32 s26, s23, s26                                 // 000000008FDC: 961A1A17
	s_add_i32 s23, s23, s26                                    // 000000008FE0: 81171A17
	s_mul_hi_u32 s23, s24, s23                                 // 000000008FE4: 96171718
	s_mul_i32 s26, s23, s25                                    // 000000008FE8: 921A1917
	s_sub_i32 s24, s24, s26                                    // 000000008FEC: 81981A18
	s_add_i32 s27, s23, 1                                      // 000000008FF0: 811B8117
	s_sub_i32 s26, s24, s25                                    // 000000008FF4: 819A1918
	s_cmp_ge_u32 s24, s25                                      // 000000008FF8: BF091918
	s_cselect_b32 s23, s27, s23                                // 000000008FFC: 8517171B
	s_cselect_b32 s26, s26, s24                                // 000000009000: 851A181A
	s_add_i32 s24, s23, 1                                      // 000000009004: 81188117
	s_cmp_ge_u32 s26, s25                                      // 000000009008: BF09191A
	s_cselect_b32 s23, s24, s23                                // 00000000900C: 85171718
	s_xor_b32 s23, s23, s20                                    // 000000009010: 88171417
	s_sub_i32 s20, s23, s20                                    // 000000009014: 81941417
	s_mul_i32 s22, s20, s22                                    // 000000009018: 92161614
	s_sub_i32 s21, s21, s22                                    // 00000000901C: 81951615
	s_add_i32 s3, s21, s3                                      // 000000009020: 81030315
	s_sub_i32 s2, s3, s2                                       // 000000009024: 81820203
	s_mov_b32 s3, s2                                           // 000000009028: BE830002
	s_mov_b32 s2, s20                                          // 00000000902C: BE820014
	s_add_i32 s20, s9, 15                                      // 000000009030: 81148F09
	s_add_i32 s21, s10, 63                                     // 000000009034: 8115BF0A
	s_ashr_i32 s22, s21, 31                                    // 000000009038: 90169F15
	s_lshr_b32 s22, s22, 26                                    // 00000000903C: 8F169A16
	s_add_i32 s21, s21, s22                                    // 000000009040: 81151615
	s_ashr_i32 s21, s21, 6                                     // 000000009044: 90158615
	s_ashr_i32 s22, s20, 31                                    // 000000009048: 90169F14
	s_lshr_b32 s22, s22, 26                                    // 00000000904C: 8F169A16
	s_add_i32 s20, s20, s22                                    // 000000009050: 81141614
	s_ashr_i32 s20, s20, 6                                     // 000000009054: 90148614
	s_lshl_b32 s25, s21, 12                                    // 000000009058: 8E198C15
	s_lshl_b32 s26, s21, 10                                    // 00000000905C: 8E1A8A15
	s_add_i32 s20, s20, -1                                     // 000000009060: 8114C114
	s_mul_i32 s20, s25, s20                                    // 000000009064: 92141419
	s_add_i32 s18, s18, -1                                     // 000000009068: 8112C112
	s_mul_i32 s18, s18, s26                                    // 00000000906C: 92121A12
	s_add_i32 s20, s26, s20                                    // 000000009070: 8114141A
	s_add_i32 s22, s20, s18                                    // 000000009074: 81161214
	s_add_i32 s18, s10, 0x7f                                   // 000000009078: 8112FF0A 0000007F
	s_ashr_i32 s20, s18, 31                                    // 000000009080: 90149F12
	s_lshr_b32 s20, s20, 25                                    // 000000009084: 8F149914
	s_add_i32 s18, s18, s20                                    // 000000009088: 81121412
	s_ashr_i32 s20, s18, 7                                     // 00000000908C: 90148712
	s_add_i32 s18, s20, -1                                     // 000000009090: 8112C114
	s_mul_i32 s23, s18, s8                                     // 000000009094: 92170812
	s_add_i32 s23, s33, s23                                    // 000000009098: 81171721
	s_lshl_b32 s23, s23, 2                                     // 00000000909C: 8E178217
	s_add_i32 s24, s9, 0x7f                                    // 0000000090A0: 8118FF09 0000007F
	s_ashr_i32 s27, s24, 31                                    // 0000000090A8: 901B9F18
	s_lshr_b32 s27, s27, 25                                    // 0000000090AC: 8F1B991B
	s_add_i32 s24, s24, s27                                    // 0000000090B0: 81181B18
	s_ashr_i32 s24, s24, 7                                     // 0000000090B4: 90188718
	s_add_i32 s24, s24, -1                                     // 0000000090B8: 8118C118
	s_mul_i32 s24, s24, s20                                    // 0000000090BC: 92181418
	s_add_i32 s18, s18, s24                                    // 0000000090C0: 81121812
	s_lshl_b32 s18, s18, 2                                     // 0000000090C4: 8E128212
	s_lshl_b32 s24, s3, 4                                      // 0000000090C8: 8E188403
	v_lshrrev_b32_e32 v43, 4, v0                               // 0000000090CC: 20560084
	v_and_b32_e32 v54, 15, v0                                  // 0000000090D0: 266C008F
	v_add_u32_e32 v23, s24, v43                                // 0000000090D4: 682E5618
	v_lshlrev_b32_e32 v60, 4, v54                              // 0000000090D8: 24786C84
	v_mul_lo_u32 v49, v23, s11                                 // 0000000090DC: D2850031 00001717
	v_add_u32_e32 v22, v49, v60                                // 0000000090E4: 682C7931
	v_lshrrev_b32_e32 v56, 6, v0                               // 0000000090E8: 20700086
	v_lshlrev_b32_e32 v1, 4, v0                                // 0000000090EC: 24020084
	v_and_b32_e32 v55, 0x3f0, v1                               // 0000000090F0: 266E02FF 000003F0
	s_mul_i32 s25, s2, s25                                     // 0000000090F8: 92191902
	v_mul_lo_u32 v1, s26, v56                                  // 0000000090FC: D2850001 0002701A
	v_or_b32_e32 v1, v1, v55                                   // 000000009104: 28026F01
	v_add_u32_e32 v24, s25, v1                                 // 000000009108: 68300219
	v_or_b32_e32 v1, s24, v54                                  // 00000000910C: 28026C18
	s_lshr_b32 s24, s2, 31                                     // 000000009110: 8F189F02
	s_add_i32 s24, s2, s24                                     // 000000009114: 81181802
	s_lshr_b32 s24, s24, 1                                     // 000000009118: 8F188118
	s_mul_i32 s20, s24, s20                                    // 00000000911C: 92141418
	s_mul_i32 s11, s11, s33                                    // 000000009120: 920B210B
	s_add_i32 s26, s11, s10                                    // 000000009124: 811A0A0B
	s_and_b32 s25, s13, 0xffff                                 // 000000009128: 8619FF0D 0000FFFF
	s_mov_b32 s27, 0x20000                                     // 000000009130: BE9B00FF 00020000
	s_mov_b32 s24, s12                                         // 000000009138: BE98000C
	buffer_load_dwordx4 v[2:5], v22, s[24:27], 0 offen         // 00000000913C: E05C1000 80060216
	s_and_b32 s29, s15, 0xffff                                 // 000000009144: 861DFF0F 0000FFFF
	s_mov_b32 s28, s14                                         // 00000000914C: BE9C000E
	s_mov_b32 s30, s22                                         // 000000009150: BE9E0016
	s_mov_b32 s31, s27                                         // 000000009154: BE9F001B
	buffer_load_dwordx4 v[18:21], v24, s[28:31], 0 offen       // 000000009158: E05C1000 80071218
	buffer_load_dwordx4 v[10:13], v24, s[28:31], 0 offen offset:1024// 000000009160: E05C1400 80070A18
	buffer_load_dwordx4 v[14:17], v24, s[28:31], 0 offen offset:2048// 000000009168: E05C1800 80070E18
	buffer_load_dwordx4 v[6:9], v24, s[28:31], 0 offen offset:3072// 000000009170: E05C1C00 80070618
	s_add_i32 s30, s23, 4                                      // 000000009178: 811E8417
	s_and_b32 s41, s7, 0xffff                                  // 00000000917C: 8629FF07 0000FFFF
	s_mov_b32 s40, s6                                          // 000000009184: BEA80006
	s_mov_b32 s42, s30                                         // 000000009188: BEAA001E
	s_mov_b32 s43, s27                                         // 00000000918C: BEAB001B
	v_lshlrev_b32_e32 v25, 2, v1                               // 000000009190: 24320282
	v_add_u32_e32 v1, s8, v1                                   // 000000009194: 68020208
	v_lshlrev_b32_e32 v24, 2, v1                               // 000000009198: 24300282
	buffer_load_dword v28, v25, s[40:43], 0 offen              // 00000000919C: E0501000 800A1C19
	buffer_load_dword v29, v24, s[40:43], 0 offen              // 0000000091A4: E0501000 800A1D18
	s_add_i32 s18, s18, 4                                      // 0000000091AC: 81128412
	s_and_b32 s37, s17, 0xffff                                 // 0000000091B0: 8625FF11 0000FFFF
	s_mov_b32 s36, s16                                         // 0000000091B8: BEA40010
	s_mov_b32 s38, s18                                         // 0000000091BC: BEA60012
	s_mov_b32 s39, s27                                         // 0000000091C0: BEA7001B
	s_lshl_b32 s20, s20, 2                                     // 0000000091C4: 8E148214
	v_mov_b32_e32 v33, s20                                     // 0000000091C8: 7E420214
	buffer_load_dwordx2 v[26:27], v33, s[36:39], 0 offen       // 0000000091CC: E0541000 80091A21
	s_load_dword s11, s[0:1], 0x28                             // 0000000091D4: C00202C0 00000028
	v_xor_b32_e32 v24, v43, v0                                 // 0000000091DC: 2A30012B
	v_lshlrev_b32_e32 v24, 4, v24                              // 0000000091E0: 24303084
	v_and_b32_e32 v61, 0xf0, v24                               // 0000000091E4: 267A30FF 000000F0
	v_lshlrev_b32_e32 v53, 8, v43                              // 0000000091EC: 246A5688
	v_lshlrev_b32_e32 v24, 8, v54                              // 0000000091F0: 24306C88
	v_bfe_u32 v31, v0, 4, 2                                    // 0000000091F4: D1C8001F 02090900
	v_xor_b32_e32 v30, v31, v54                                // 0000000091FC: 2A3C6D1F
	v_lshl_or_b32 v48, v30, 4, v24                             // 000000009200: D2000030 0461091E
	s_ashr_i32 s0, s19, 31                                     // 000000009208: 90009F13
	s_lshr_b32 s0, s0, 28                                      // 00000000920C: 8F009C00
	s_add_i32 s19, s19, s0                                     // 000000009210: 81130013
	s_ashr_i32 s15, s19, 4                                     // 000000009214: 900F8413
	v_cmp_gt_i32_e64 s[0:1], s10, v60                          // 000000009218: D0C40000 0002780A
	v_cmp_gt_i32_e32 vcc, s8, v23                              // 000000009220: 7D882E08
	s_and_b64 s[0:1], s[0:1], vcc                              // 000000009224: 86806A00
	s_mov_b32 s23, s27                                         // 000000009228: BE97001B
	s_mov_b32 s13, s29                                         // 00000000922C: BE8D001D
	v_or_b32_e32 v32, 0x100, v60                               // 000000009230: 284078FF 00000100
	s_mov_b32 s28, s6                                          // 000000009238: BE9C0006
	s_mov_b32 s29, s41                                         // 00000000923C: BE9D0029
	v_add_u32_e32 v1, s8, v1                                   // 000000009240: 68020208
	s_mov_b32 s19, s27                                         // 000000009244: BE93001B
	s_mov_b32 s17, s37                                         // 000000009248: BE910025
	buffer_load_dwordx4 v[22:25], v22, s[24:27], 0 offen offset:256// 00000000924C: E05C1100 80061616
	v_lshlrev_b32_e32 v34, 2, v1                               // 000000009254: 24440282
	v_add_lshl_u32 v35, v1, s8, 2                              // 000000009258: D1FE0023 02081101
	buffer_load_dword v1, v34, s[40:43], 0 offen               // 000000009260: E0501000 800A0122
	buffer_load_dword v42, v35, s[40:43], 0 offen              // 000000009268: E0501000 800A2A23
	buffer_load_dwordx2 v[44:45], v33, s[36:39], 0 offen offset:8// 000000009270: E0541008 80092C21
	s_waitcnt vmcnt(4)                                         // 000000009278: BF8C0F74
	v_pk_mul_f32 v[46:47], v[26:27], v[28:29]                  // 00000000927C: D3B1402E 1802391A
	v_cndmask_b32_e64 v5, 0, v5, s[0:1]                        // 000000009284: D1000005 00020A80
	v_cndmask_b32_e64 v4, 0, v4, s[0:1]                        // 00000000928C: D1000004 00020880
	v_cndmask_b32_e64 v3, 0, v3, s[0:1]                        // 000000009294: D1000003 00020680
	v_cndmask_b32_e64 v2, 0, v2, s[0:1]                        // 00000000929C: D1000002 00020480
	v_or_b32_e32 v26, v61, v53                                 // 0000000092A4: 28346B3D
	ds_write_b128 v26, v[2:5]                                  // 0000000092A8: D9BE0000 0000021A
	v_cmp_gt_i32_e64 s[0:1], s10, v32                          // 0000000092B0: D0C40000 0002400A
	s_and_b64 s[0:1], s[0:1], vcc                              // 0000000092B8: 86806A00
	s_waitcnt lgkmcnt(0)                                       // 0000000092BC: BF8CC07F
	s_barrier                                                  // 0000000092C0: BF8A0000
	v_or_b32_e32 v2, 4, v31                                    // 0000000092C4: 28043E84
	v_xor_b32_e32 v2, v2, v54                                  // 0000000092C8: 2A046D02
	v_sub_u32_e32 v2, v2, v30                                  // 0000000092CC: 6A043D02
	v_lshlrev_b32_e32 v2, 4, v2                                // 0000000092D0: 24040484
	v_add_u32_e32 v51, v2, v48                                 // 0000000092D4: 68666102
	ds_read_b128 v[34:37], v48                                 // 0000000092D8: D9FE0000 22000030
	ds_read_b128 v[26:29], v51                                 // 0000000092E0: D9FE0000 1A000033
	v_or_b32_e32 v2, 8, v31                                    // 0000000092E8: 28043E88
	v_xor_b32_e32 v2, v2, v54                                  // 0000000092EC: 2A046D02
	v_sub_u32_e32 v2, v2, v30                                  // 0000000092F0: 6A043D02
	v_lshlrev_b32_e32 v2, 4, v2                                // 0000000092F4: 24040484
	v_add_u32_e32 v50, v2, v48                                 // 0000000092F8: 68646102
	v_or_b32_e32 v2, 12, v31                                   // 0000000092FC: 28043E8C
	v_xor_b32_e32 v2, v2, v54                                  // 000000009300: 2A046D02
	v_sub_u32_e32 v2, v2, v30                                  // 000000009304: 6A043D02
	v_lshlrev_b32_e32 v2, 4, v2                                // 000000009308: 24040484
	v_add_u32_e32 v52, v2, v48                                 // 00000000930C: 68686102
	ds_read_b128 v[38:41], v50                                 // 000000009310: D9FE0000 26000032
	ds_read_b128 v[30:33], v52                                 // 000000009318: D9FE0000 1E000034
	s_add_i32 s15, s15, -2                                     // 000000009320: 810FC20F
	v_lshlrev_b32_e32 v2, 10, v56                              // 000000009324: 2404708A
	v_lshl_or_b32 v2, s2, 12, v2                               // 000000009328: D2000002 04091802
	v_mul_lo_u32 v2, s21, v2                                   // 000000009330: D2850002 00020415
	v_or_b32_e32 v2, v2, v55                                   // 000000009338: 28046F02
	v_add_u32_e32 v55, 0xfffff000, v2                          // 00000000933C: 686E04FF FFFFF000
	v_lshlrev_b32_e32 v54, 2, v54                              // 000000009344: 246C6C82
	s_mul_i32 s21, s8, 24                                      // 000000009348: 92159808
	s_lshl_b32 s6, s3, 6                                       // 00000000934C: 8E068603
	s_add_i32 s21, s6, s21                                     // 000000009350: 81151506
	v_mov_b32_e32 v56, s21                                     // 000000009354: 7E700215
	s_lshl_b32 s35, s8, 4                                      // 000000009358: 8E238408
	s_mul_i32 s21, s8, 28                                      // 00000000935C: 92159C08
	s_add_i32 s21, s6, s21                                     // 000000009360: 81151506
	v_mov_b32_e32 v57, s21                                     // 000000009364: 7E720215
	s_mul_i32 s21, s8, 20                                      // 000000009368: 92159408
	s_add_i32 s21, s6, s21                                     // 00000000936C: 81151506
	v_mov_b32_e32 v58, s21                                     // 000000009370: 7E740215
	s_add_i32 s6, s6, s35                                      // 000000009374: 81062306
	v_mov_b32_e32 v59, s6                                      // 000000009378: 7E760206
	s_add_i32 s36, s20, 24                                     // 00000000937C: 81249814
	v_or_b32_e32 v60, 0x300, v60                               // 000000009380: 287878FF 00000300
	v_mov_b32_e32 v5, 0                                        // 000000009388: 7E0A0280
	v_add_u32_e32 v53, v61, v53                                // 00000000938C: 686A6B3D
	s_mov_b32 s20, s14                                         // 000000009390: BE94000E
	s_mov_b32 s21, s13                                         // 000000009394: BE95000D
	v_mov_b32_e32 v4, 0                                        // 000000009398: 7E080280
	v_mov_b32_e32 v3, 0                                        // 00000000939C: 7E060280
	v_mov_b32_e32 v2, 0                                        // 0000000093A0: 7E040280
	s_waitcnt lgkmcnt(3)                                       // 0000000093A4: BF8CC37F
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[18:19], v[34:35], 0// 0000000093A8: D3F30042 02024512
	s_waitcnt vmcnt(5) lgkmcnt(1)                              // 0000000093B0: BF8C0175
	v_mfma_f32_16x16x32_fp8_fp8 v[62:65], v[14:15], v[38:39], 0// 0000000093B4: D3F3003E 02024D0E
	v_mov_b32_e32 v74, v55                                     // 0000000093BC: 7E940337
	v_mfma_f32_16x16x32_fp8_fp8 v[34:37], v[20:21], v[36:37], v[66:69]// 0000000093C0: D3F30022 050A4914
	v_add_u32_e32 v61, v49, v60                                // 0000000093C8: 687A7931
	v_add_u32_e32 v55, 0x2000, v74                             // 0000000093CC: 686E94FF 00002000
	v_add_u32_e32 v75, 0xffffff00, v61                         // 0000000093D4: 68967AFF FFFFFF00
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[16:17], v[40:41], v[62:65]// 0000000093DC: D3F30026 04FA5110
	buffer_load_dwordx4 v[18:21], v55, s[20:23], 0 offen       // 0000000093E4: E05C1000 80051237
	buffer_load_dwordx4 v[14:17], v55, s[20:23], 0 offen offset:1024// 0000000093EC: E05C1400 80050E37
	buffer_load_dwordx4 v[66:69], v55, s[20:23], 0 offen offset:2048// 0000000093F4: E05C1800 80054237
	v_mfma_f32_16x16x32_fp8_fp8 v[70:73], v[10:11], v[26:27], v[34:37]// 0000000093FC: D3F30046 048A350A
	s_nop 2                                                    // 000000009404: BF800002
	buffer_load_dwordx4 v[34:37], v55, s[20:23], 0 offen offset:3072// 000000009408: E05C1C00 80052237
	s_waitcnt lgkmcnt(0)                                       // 000000009410: BF8CC07F
	s_barrier                                                  // 000000009414: BF8A0000
	s_waitcnt vmcnt(8)                                         // 000000009418: BF8C0F78
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[6:7], v[30:31], v[38:41]// 00000000941C: D3F30026 049A3D06
	buffer_load_dwordx4 v[62:65], v75, s[24:27], 0 offen       // 000000009424: E05C1000 80063E4B
	v_add_u32_e32 v6, 0xffffff00, v60                          // 00000000942C: 680C78FF FFFFFF00
	s_waitcnt vmcnt(8)                                         // 000000009434: BF8C0F78
	v_cndmask_b32_e64 v25, 0, v25, s[0:1]                      // 000000009438: D1000019 00023280
	v_cndmask_b32_e64 v24, 0, v24, s[0:1]                      // 000000009440: D1000018 00023080
	v_cndmask_b32_e64 v23, 0, v23, s[0:1]                      // 000000009448: D1000017 00022E80
	v_cndmask_b32_e64 v22, 0, v22, s[0:1]                      // 000000009450: D1000016 00022C80
	v_add_u32_e32 v74, 0x3000, v74                             // 000000009458: 689494FF 00003000
	v_mfma_f32_16x16x32_fp8_fp8 v[10:13], v[12:13], v[28:29], v[70:73]// 000000009460: D3F3000A 051A390C
	v_cmp_gt_i32_e64 s[0:1], s10, v6                           // 000000009468: D0C40000 00020C0A
	ds_write_b128 v53, v[22:25]                                // 000000009470: D9BE0000 00001635
	s_and_b64 s[0:1], vcc, s[0:1]                              // 000000009478: 8680006A
	v_mfma_f32_16x16x32_fp8_fp8 v[6:9], v[8:9], v[32:33], v[38:41]// 00000000947C: D3F30006 049A4108
	s_nop 2                                                    // 000000009484: BF800002
	v_fmac_f32_e32 v2, v10, v46                                // 000000009488: 76045D0A
	v_fmac_f32_e32 v3, v11, v46                                // 00000000948C: 76065D0B
	v_fmac_f32_e32 v4, v12, v46                                // 000000009490: 76085D0C
	v_fmac_f32_e32 v5, v13, v46                                // 000000009494: 760A5D0D
	s_nop 0                                                    // 000000009498: BF800000
	v_fmac_f32_e32 v2, v6, v47                                 // 00000000949C: 76045F06
	v_fmac_f32_e32 v3, v7, v47                                 // 0000000094A0: 76065F07
	v_fmac_f32_e32 v4, v8, v47                                 // 0000000094A4: 76085F08
	v_fmac_f32_e32 v5, v9, v47                                 // 0000000094A8: 760A5F09
	s_waitcnt lgkmcnt(0)                                       // 0000000094AC: BF8CC07F
	s_barrier                                                  // 0000000094B0: BF8A0000
	ds_read_b128 v[10:13], v48                                 // 0000000094B4: D9FE0000 0A000030
	ds_read_b128 v[6:9], v51                                   // 0000000094BC: D9FE0000 06000033
	ds_read_b128 v[22:25], v50                                 // 0000000094C4: D9FE0000 16000032
	ds_read_b128 v[26:29], v52                                 // 0000000094CC: D9FE0000 1A000034
	s_waitcnt vmcnt(4) lgkmcnt(3)                              // 0000000094D4: BF8C0374
	v_mfma_f32_16x16x32_fp8_fp8 v[30:33], v[18:19], v[10:11], 0// 0000000094D8: D3F3001E 02021512
	v_add_u32_e32 v18, v54, v59                                // 0000000094E0: 68247736
	v_add_u32_e32 v19, v54, v58                                // 0000000094E4: 68267536
	v_mfma_f32_16x16x32_fp8_fp8 v[10:13], v[20:21], v[12:13], v[30:33]// 0000000094E8: D3F3000A 047A1914
	buffer_load_dword v70, v18, s[28:31], 0 offen              // 0000000094F0: E0501000 80074612
	buffer_load_dword v71, v19, s[28:31], 0 offen              // 0000000094F8: E0501000 80074713
	s_add_i32 s12, s36, -8                                     // 000000009500: 810CC824
	v_mov_b32_e32 v38, s12                                     // 000000009504: 7E4C020C
	s_waitcnt vmcnt(5) lgkmcnt(2)                              // 000000009508: BF8C0275
	v_mfma_f32_16x16x32_fp8_fp8 v[30:33], v[14:15], v[6:7], v[10:13]// 00000000950C: D3F3001E 042A0D0E
	buffer_load_dwordx4 v[18:21], v74, s[20:23], 0 offen       // 000000009514: E05C1000 8005124A
	s_nop 1                                                    // 00000000951C: BF800001
	buffer_load_dwordx4 v[10:13], v74, s[20:23], 0 offen offset:1024// 000000009520: E05C1400 80050A4A
	buffer_load_dwordx2 v[46:47], v38, s[16:19], 0 offen       // 000000009528: E0541000 80042E26
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[16:17], v[8:9], v[30:33]// 000000009530: D3F30026 047A1110
	buffer_load_dwordx4 v[14:17], v74, s[20:23], 0 offen offset:2048// 000000009538: E05C1800 80050E4A
	buffer_load_dwordx4 v[6:9], v74, s[20:23], 0 offen offset:3072// 000000009540: E05C1C00 8005064A
	s_waitcnt vmcnt(9) lgkmcnt(0)                              // 000000009548: BF8C0079
	v_mfma_f32_16x16x32_fp8_fp8 v[30:33], v[66:67], v[22:23], 0// 00000000954C: D3F3001E 02022D42
	s_barrier                                                  // 000000009554: BF8A0000
	v_mfma_f32_16x16x32_fp8_fp8 v[30:33], v[68:69], v[24:25], v[30:33]// 000000009558: D3F3001E 047A3144
	buffer_load_dwordx4 v[22:25], v61, s[24:27], 0 offen       // 000000009560: E05C1000 8006163D
	s_waitcnt vmcnt(8)                                         // 000000009568: BF8C0F78
	v_cndmask_b32_e64 v65, 0, v65, s[0:1]                      // 00000000956C: D1000041 00028280
	v_cndmask_b32_e64 v64, 0, v64, s[0:1]                      // 000000009574: D1000040 00028080
	v_cndmask_b32_e64 v63, 0, v63, s[0:1]                      // 00000000957C: D100003F 00027E80
	v_cndmask_b32_e64 v62, 0, v62, s[0:1]                      // 000000009584: D100003E 00027C80
	ds_write_b128 v53, v[62:65]                                // 00000000958C: D9BE0000 00003E35
	v_mfma_f32_16x16x32_fp8_fp8 v[30:33], v[34:35], v[26:27], v[30:33]// 000000009594: D3F3001E 047A3522
	v_mul_f32_e32 v1, v1, v44                                  // 00000000959C: 0A025901
	v_fmac_f32_e32 v2, v38, v1                                 // 0000000095A0: 76040326
	v_fmac_f32_e32 v3, v39, v1                                 // 0000000095A4: 76060327
	v_fmac_f32_e32 v4, v40, v1                                 // 0000000095A8: 76080328
	v_fmac_f32_e32 v5, v41, v1                                 // 0000000095AC: 760A0329
	v_mul_f32_e32 v1, v42, v45                                 // 0000000095B0: 0A025B2A
	v_cmp_gt_i32_e64 s[0:1], s10, v60                          // 0000000095B4: D0C40000 0002780A
	s_and_b64 s[0:1], vcc, s[0:1]                              // 0000000095BC: 8680006A
	v_mfma_f32_16x16x32_fp8_fp8 v[26:29], v[36:37], v[28:29], v[30:33]// 0000000095C0: D3F3001A 047A3924
	s_nop 6                                                    // 0000000095C8: BF800006
	v_fmac_f32_e32 v2, v26, v1                                 // 0000000095CC: 7604031A
	v_fmac_f32_e32 v3, v27, v1                                 // 0000000095D0: 7606031B
	v_fmac_f32_e32 v4, v28, v1                                 // 0000000095D4: 7608031C
	v_fmac_f32_e32 v5, v29, v1                                 // 0000000095D8: 760A031D
	s_waitcnt lgkmcnt(0)                                       // 0000000095DC: BF8CC07F
	s_barrier                                                  // 0000000095E0: BF8A0000
	ds_read_b128 v[34:37], v48                                 // 0000000095E4: D9FE0000 22000030
	ds_read_b128 v[26:29], v51                                 // 0000000095EC: D9FE0000 1A000033
	ds_read_b128 v[38:41], v50                                 // 0000000095F4: D9FE0000 26000032
	ds_read_b128 v[30:33], v52                                 // 0000000095FC: D9FE0000 1E000034
	v_add_u32_e32 v62, v54, v56                                // 000000009604: 687C7136
	v_add_u32_e32 v63, v54, v57                                // 000000009608: 687E7336
	v_mov_b32_e32 v61, s36                                     // 00000000960C: 7E7A0224
	buffer_load_dword v1, v62, s[28:31], 0 offen               // 000000009610: E0501000 8007013E
	buffer_load_dword v42, v63, s[28:31], 0 offen              // 000000009618: E0501000 80072A3F
	buffer_load_dwordx2 v[44:45], v61, s[16:19], 0 offen       // 000000009620: E0541000 80042C3D
	s_waitcnt vmcnt(6)                                         // 000000009628: BF8C0F76
	v_pk_mul_f32 v[46:47], v[46:47], v[70:71]                  // 00000000962C: D3B1402E 18028D2E
	s_add_i32 s34, s34, 2                                      // 000000009634: 81228222
	v_add_u32_e32 v56, s35, v56                                // 000000009638: 68707023
	v_add_u32_e32 v57, s35, v57                                // 00000000963C: 68727223
	v_add_u32_e32 v58, s35, v58                                // 000000009640: 68747423
	v_add_u32_e32 v59, s35, v59                                // 000000009644: 68767623
	s_add_i32 s36, s36, 16                                     // 000000009648: 81249024
	s_andn2_b64 s[6:7], s[6:7], exec                           // 00000000964C: 89867E06
	s_and_b64 s[38:39], s[0:1], exec                           // 000000009650: 86A67E00
	s_or_b64 s[6:7], s[6:7], s[38:39]                          // 000000009654: 87862606
	s_cmp_lt_i32 s34, s15                                      // 000000009658: BF040F22
	v_add_u32_e32 v60, 0x200, v60                              // 00000000965C: 687878FF 00000200
	s_cbranch_scc1 65359                                       // 000000009664: BF85FF4F <_ZN2ck59kernel_gemm_xdl_cshuffle_v3_multi_d_blockscale_b_preshuffleINS_58GridwiseGemmMultiD_blockscale_xdl_cshuffle_v3_b_preshuffleINS_13tensor_layout4gemm8RowMajorENS3_11ColumnMajorENS_5TupleIJEEES4_NS_9f8_fnuz_tES8_ffS7_DF16bNS_16tensor_operation12element_wise11PassThroughESB_SB_LNS9_6device18GemmSpecializationE7ELi256ELi1ELi128ELi128ELi16ELi64ELi256ELi16ELi16ELi16ELi16ELi1ELi1ENS_8SequenceIJLi16ELi16ELi1EEEENSE_IJLi1ELi0ELi2EEEESG_Li2ELi16ELi16ELb0ELi0ESF_SG_SG_Li2ELi16ELi16ELb0ELi0ELi1ELi1ENSE_IJLi1ELi16ELi1ELi16EEEENSE_IJLi4EEEELNS_26BlockGemmPipelineSchedulerE0ELNS_24BlockGemmPipelineVersionE0ES8_S8_S8_S8_EELb1ELNS_25InMemoryDataOperationEnumE0ELi2ELNS_10TailNumberE1EEEvNT_8ArgumentE+0x5a4>
	v_add_u32_e32 v49, 0x2000, v55                             // 000000009668: 68626EFF 00002000
	s_mov_b32 s20, s14                                         // 000000009670: BE94000E
	s_mov_b32 s21, s13                                         // 000000009674: BE95000D
	s_waitcnt lgkmcnt(3)                                       // 000000009678: BF8CC37F
	v_mfma_f32_16x16x32_fp8_fp8 v[62:65], v[18:19], v[34:35], 0// 00000000967C: D3F3003E 02024512
	buffer_load_dwordx4 v[58:61], v49, s[20:23], 0 offen       // 000000009684: E05C1000 80053A31
	s_waitcnt vmcnt(6) lgkmcnt(1)                              // 00000000968C: BF8C0176
	v_mfma_f32_16x16x32_fp8_fp8 v[66:69], v[14:15], v[38:39], 0// 000000009690: D3F30042 02024D0E
	buffer_load_dwordx4 v[54:57], v49, s[20:23], 0 offen offset:2048// 000000009698: E05C1800 80053631
	v_mfma_f32_16x16x32_fp8_fp8 v[62:65], v[20:21], v[36:37], v[62:65]// 0000000096A0: D3F3003E 04FA4914
	buffer_load_dwordx4 v[34:37], v49, s[20:23], 0 offen offset:1024// 0000000096A8: E05C1400 80052231
	v_mfma_f32_16x16x32_fp8_fp8 v[18:21], v[16:17], v[40:41], v[66:69]// 0000000096B0: D3F30012 050A5110
	buffer_load_dwordx4 v[14:17], v49, s[20:23], 0 offen offset:3072// 0000000096B8: E05C1C00 80050E31
	v_mfma_f32_16x16x32_fp8_fp8 v[38:41], v[10:11], v[26:27], v[62:65]// 0000000096C0: D3F30026 04FA350A
	s_waitcnt vmcnt(7)                                         // 0000000096C8: BF8C0F77
	v_cndmask_b32_e64 v25, 0, v25, s[6:7]                      // 0000000096CC: D1000019 001A3280
	v_cndmask_b32_e64 v24, 0, v24, s[6:7]                      // 0000000096D4: D1000018 001A3080
	v_cndmask_b32_e64 v23, 0, v23, s[6:7]                      // 0000000096DC: D1000017 001A2E80
	s_waitcnt lgkmcnt(0)                                       // 0000000096E4: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[18:21], v[6:7], v[30:31], v[18:21]// 0000000096E8: D3F30012 044A3D06
	v_cndmask_b32_e64 v22, 0, v22, s[6:7]                      // 0000000096F0: D1000016 001A2C80
	s_waitcnt lgkmcnt(0)                                       // 0000000096F8: BF8CC07F
	v_mfma_f32_16x16x32_fp8_fp8 v[10:13], v[12:13], v[28:29], v[38:41]// 0000000096FC: D3F3000A 049A390C
	s_barrier                                                  // 000000009704: BF8A0000
	ds_write_b128 v53, v[22:25]                                // 000000009708: D9BE0000 00001635
	v_mfma_f32_16x16x32_fp8_fp8 v[6:9], v[8:9], v[32:33], v[18:21]// 000000009710: D3F30006 044A4108
	s_nop 3                                                    // 000000009718: BF800003
	v_fmac_f32_e32 v2, v10, v46                                // 00000000971C: 76045D0A
	v_fmac_f32_e32 v3, v11, v46                                // 000000009720: 76065D0B
	v_fmac_f32_e32 v4, v12, v46                                // 000000009724: 76085D0C
	v_fmac_f32_e32 v5, v13, v46                                // 000000009728: 760A5D0D
	s_nop 0                                                    // 00000000972C: BF800000
	v_fmac_f32_e32 v2, v6, v47                                 // 000000009730: 76045F06
	v_fmac_f32_e32 v3, v7, v47                                 // 000000009734: 76065F07
	v_fmac_f32_e32 v4, v8, v47                                 // 000000009738: 76085F08
	v_fmac_f32_e32 v5, v9, v47                                 // 00000000973C: 760A5F09
	s_waitcnt lgkmcnt(0)                                       // 000000009740: BF8CC07F
	s_barrier                                                  // 000000009744: BF8A0000
	ds_read_b128 v[20:23], v48                                 // 000000009748: D9FE0000 14000030
	ds_read_b128 v[10:13], v51                                 // 000000009750: D9FE0000 0A000033
	s_waitcnt vmcnt(3) lgkmcnt(1)                              // 000000009758: BF8C0173
	v_mfma_f32_16x16x32_fp8_fp8 v[30:33], v[58:59], v[20:21], 0// 00000000975C: D3F3001E 0202293A
	ds_read_b128 v[18:21], v50                                 // 000000009764: D9FE0000 12000032
	ds_read_b128 v[6:9], v52                                   // 00000000976C: D9FE0000 06000034
	s_waitcnt vmcnt(2) lgkmcnt(1)                              // 000000009774: BF8C0172
	v_mfma_f32_16x16x32_fp8_fp8 v[26:29], v[54:55], v[18:19], 0// 000000009778: D3F3001A 02022536
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[60:61], v[22:23], v[30:33]// 000000009780: D3F30016 047A2D3C
	s_nop 2                                                    // 000000009788: BF800002
	v_lshlrev_b32_e32 v31, 2, v0                               // 00000000978C: 243E0082
	s_mul_i32 s0, s33, s11                                     // 000000009790: 92000B21
	v_mul_f32_e32 v30, v1, v44                                 // 000000009794: 0A3C5901
	v_mfma_f32_16x16x32_fp8_fp8 v[18:21], v[56:57], v[20:21], v[26:29]// 000000009798: D3F30012 046A2938
	s_nop 2                                                    // 0000000097A0: BF800002
	v_mul_f32_e32 v27, v45, v42                                // 0000000097A4: 0A36552D
	v_lshl_or_b32 v26, s3, 4, v43                              // 0000000097A8: D200001A 04AD0803
	v_lshl_or_b32 v0, v0, 8, v0                                // 0000000097B0: D2000000 04011100
	s_waitcnt vmcnt(1)                                         // 0000000097B8: BF8C0F71
	v_mfma_f32_16x16x32_fp8_fp8 v[22:25], v[34:35], v[10:11], v[22:25]// 0000000097BC: D3F30016 045A1522
	v_lshlrev_b32_e32 v1, 4, v43                               // 0000000097C4: 24025684
	s_movk_i32 s1, 0xfc0                                       // 0000000097C8: B0010FC0
	s_movk_i32 s6, 0x7fff                                      // 0000000097CC: B0067FFF
	s_waitcnt vmcnt(0) lgkmcnt(0)                              // 0000000097D0: BF8C0070
	v_mfma_f32_16x16x32_fp8_fp8 v[18:21], v[14:15], v[6:7], v[18:21]// 0000000097D4: D3F30012 044A0D0E
	v_mov_b32_e32 v14, 0x7fc0                                  // 0000000097DC: 7E1C02FF 00007FC0
	v_and_b32_e32 v15, 60, v31                                 // 0000000097E4: 261E3EBC
	v_and_b32_e32 v1, 48, v1                                   // 0000000097E8: 260202B0
	v_mfma_f32_16x16x32_fp8_fp8 v[10:13], v[36:37], v[12:13], v[22:25]// 0000000097EC: D3F3000A 045A1924
	v_and_or_b32 v1, v0, s1, v1                                // 0000000097F4: D2010001 04040300
	v_lshlrev_b32_e32 v0, 2, v15                               // 0000000097FC: 24001E82
	v_lshl_or_b32 v0, v43, 8, v0                               // 000000009800: D2000000 0401112B
	v_mfma_f32_16x16x32_fp8_fp8 v[6:9], v[16:17], v[8:9], v[18:21]// 000000009808: D3F30006 044A1110
	s_nop 2                                                    // 000000009810: BF800002
	v_fmac_f32_e32 v2, v10, v30                                // 000000009814: 76043D0A
	v_fmac_f32_e32 v3, v11, v30                                // 000000009818: 76063D0B
	v_fmac_f32_e32 v4, v12, v30                                // 00000000981C: 76083D0C
	v_fmac_f32_e32 v5, v13, v30                                // 000000009820: 760A3D0D
	s_nop 0                                                    // 000000009824: BF800000
	v_fmac_f32_e32 v2, v6, v27                                 // 000000009828: 76043706
	v_fmac_f32_e32 v3, v7, v27                                 // 00000000982C: 76063707
	v_fmac_f32_e32 v4, v8, v27                                 // 000000009830: 76083708
	v_fmac_f32_e32 v5, v9, v27                                 // 000000009834: 760A3709
	s_waitcnt lgkmcnt(0)                                       // 000000009838: BF8CC07F
	s_barrier                                                  // 00000000983C: BF8A0000
	ds_write_b128 v1, v[2:5]                                   // 000000009840: D9BE0000 00000201
	s_waitcnt lgkmcnt(0)                                       // 000000009848: BF8CC07F
	s_barrier                                                  // 00000000984C: BF8A0000
	ds_read_b128 v[0:3], v0                                    // 000000009850: D9FE0000 00000000
	s_add_i32 s3, s0, s9                                       // 000000009858: 81030900
	v_lshl_or_b32 v6, s2, 6, v15                               // 00000000985C: D2000006 043D0C02
	v_mad_u64_u32 v[4:5], s[0:1], v26, s11, v[6:7]             // 000000009864: D1E80004 0418171A
	s_waitcnt lgkmcnt(0)                                       // 00000000986C: BF8CC07F
	v_bfe_u32 v9, v2, 16, 1                                    // 000000009870: D1C80009 02052102
	v_bfe_u32 v8, v3, 16, 1                                    // 000000009878: D1C80008 02052103
	v_bfe_u32 v7, v0, 16, 1                                    // 000000009880: D1C80007 02052100
	v_bfe_u32 v5, v1, 16, 1                                    // 000000009888: D1C80005 02052101
	v_add3_u32 v5, v1, v5, s6                                  // 000000009890: D1FF0005 001A0B01
	v_add3_u32 v7, v0, v7, s6                                  // 000000009898: D1FF0007 001A0F00
	v_add3_u32 v8, v3, v8, s6                                  // 0000000098A0: D1FF0008 001A1103
	v_add3_u32 v9, v2, v9, s6                                  // 0000000098A8: D1FF0009 001A1302
	v_lshrrev_b32_e32 v9, 16, v9                               // 0000000098B0: 20121290
	v_lshrrev_b32_e32 v8, 16, v8                               // 0000000098B4: 20101090
	v_lshrrev_b32_e32 v7, 16, v7                               // 0000000098B8: 200E0E90
	v_lshrrev_b32_e32 v5, 16, v5                               // 0000000098BC: 200A0A90
	v_cmp_o_f32_e32 vcc, v2, v2                                // 0000000098C0: 7C8E0502
	s_nop 1                                                    // 0000000098C4: BF800001
	v_cndmask_b32_e32 v2, v14, v9, vcc                         // 0000000098C8: 0004130E
	v_cmp_o_f32_e32 vcc, v3, v3                                // 0000000098CC: 7C8E0703
	s_nop 1                                                    // 0000000098D0: BF800001
	v_cndmask_b32_e32 v3, v14, v8, vcc                         // 0000000098D4: 0006110E
	s_mov_b32 s0, 0x5040100                                    // 0000000098D8: BE8000FF 05040100
	v_perm_b32 v3, v3, v2, s0                                  // 0000000098E0: D1ED0003 00020503
	v_cmp_o_f32_e32 vcc, v0, v0                                // 0000000098E8: 7C8E0100
	s_nop 1                                                    // 0000000098EC: BF800001
	v_cndmask_b32_e32 v0, v14, v7, vcc                         // 0000000098F0: 00000F0E
	v_cmp_o_f32_e32 vcc, v1, v1                                // 0000000098F4: 7C8E0301
	s_nop 1                                                    // 0000000098F8: BF800001
	v_cndmask_b32_e32 v1, v14, v5, vcc                         // 0000000098FC: 00020B0E
	v_perm_b32 v2, v1, v0, s0                                  // 000000009900: D1ED0002 00020101
	v_cmp_gt_i32_e32 vcc, s9, v6                               // 000000009908: 7D880C09
	v_cmp_gt_i32_e64 s[0:1], s8, v26                           // 00000000990C: D0C40000 00023408
	s_lshl_b32 s6, s3, 1                                       // 000000009914: 8E068103
	s_and_b32 s5, s5, 0xffff                                   // 000000009918: 8605FF05 0000FFFF
	s_mov_b32 s7, 0x20000                                      // 000000009920: BE8700FF 00020000
	v_bfrev_b32_e32 v0, 1                                      // 000000009928: 7E005881
	s_and_b64 s[0:1], s[0:1], vcc                              // 00000000992C: 86806A00
	v_cndmask_b32_e64 v0, v0, 0, s[0:1]                        // 000000009930: D1000000 00010100
	v_lshl_add_u32 v0, v4, 1, v0                               // 000000009938: D1FD0000 04010304
	buffer_store_dwordx2 v[2:3], v0, s[4:7], 0 offen           // 000000009940: E0741000 80010200
	s_endpgm                                                   // 000000009948: BF810000
		...
